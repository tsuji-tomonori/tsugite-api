"""独立した書き手、期限を越えた計算、外部保存後の中断を再現する。"""

import json
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
from unittest.mock import Mock

import pytest
import yaml
from app.core import chat_jobs as jobs
from app.core.auth import Actor
from botocore.exceptions import ClientError
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import Session

from packages.backend.tests.conftest import contract_cache as contract_cache
from packages.backend.tests.conftest import portal as portal
from tests.recovery.contracts import states
from tests.support.board_transactions import fail_audit_commit
from tests.support.catalog import FORM, headers, publish_asset


@pytest.mark.parametrize(
    "scope",
    [
        pytest.param("publication", marks=pytest.mark.case_detail("公開申請の並列段階を判断する")),
        pytest.param("usage", marks=pytest.mark.case_detail("利用申請の並列段階を判断する")),
    ],
)
def test_review_race(portal, monkeypatch, scope):
    """同じ版を読んだ二人の判断を競合させ、再送後の各判断・合流・監査を確認する。"""
    trace = states("reviewrace.retryTest")
    admin, owner, user = (headers(portal, who) for who in ("admin", "provider", "consumer"))
    email = "reviewer@example.test"
    portal.post(
        "/api/members",
        headers=admin,
        json={"email": email, "full_name": "審査 太郎", "project": "supply"},
    ).raise_for_status()
    people = [admin, headers(portal, email)]
    flow = [{"reviewer": "admin"}, {"reviewer": "member/supply"}, {"reviewer": "admin", "after": [0, 1]}]
    form = dict(FORM)
    if scope == "publication":
        portal.put("/api/publication-policy", headers=admin, json={"flow": flow}).raise_for_status()
    else:
        form["offers"] = {"sandbox": {"route": "flow", "flow": flow}}
    asset = portal.post("/api/apis", headers=owner, json=form).raise_for_status().json()
    url = "/api/apis/" + asset["id"]
    if scope == "publication":
        row = portal.put(url + "/publication?published=true", headers=owner).raise_for_status().json()
        endpoint, decision = url + "/publication-decisions", {"approved": True}
    else:
        publish_asset(portal, url, owner).raise_for_status()
        row = (
            portal.post(
                url + "/requests",
                headers=user,
                json={"environment": "sandbox", "project": "finance", "reason": "検証"},
            )
            .raise_for_status()
            .json()
        )
        endpoint, decision = "/api/requests/" + row["id"], {"action": "approve"}

    def decide(node, revision):
        return portal.post(
            endpoint,
            headers=people[node % 2],
            json={**decision, "node": node, "reason": f"判断{node}", "revision": revision},
        )

    def audit():
        return (
            portal.get(
                "/api/audit",
                params={
                    "asset_id": asset["id"],
                    "action": "publication.approve" if scope == "publication" else "step.approve",
                },
                headers=admin,
            )
            .raise_for_status()
            .json()
        )

    def current():
        if scope == "publication":
            return portal.get(url, headers=owner).raise_for_status().json()
        return portal.get("/api/requests", headers=user).raise_for_status().json()[0]

    before = current()
    with fail_audit_commit("publication.approve" if scope == "publication" else "step.approve"):
        assert decide(0, row["revision"]).status_code == 409
    assert current() == before and audit() == []

    # 両セッションが同じ行を読み、実際に書き込む直前で合流させる。
    from app.core.review_flow import select_node

    barrier = Barrier(2, timeout=15)

    def synchronized(nodes, node):
        selected = select_node(nodes, node)
        barrier.wait()
        return selected

    module = "app.apis.provider.publish" if scope == "publication" else "app.core.grant_decisions"
    with monkeypatch.context() as patch, ThreadPoolExecutor(2) as executor:
        patch.setattr(f"{module}.select_node", synchronized)
        requests = [executor.submit(decide, i, row["revision"]) for i in range(2)]
        codes = [future.result().status_code for future in requests]
    assert sorted(codes) == [200, 409] and trace[2]["conflict"]
    assert len(audit()) == trace[2]["history"]
    assert decide(2, current()["revision"]).status_code == 403
    loser = codes.index(409)
    decide(loser, current()["revision"]).raise_for_status()
    histories = audit()
    assert len(histories) == trace[3]["history"]
    assert {r["detail"][-3:] for r in histories} == {"判断0", "判断1"}
    assert len({r["actor"] for r in histories}) == 2
    ready = current()["revision"]
    decide(2, ready).raise_for_status()
    assert decide(2, ready).status_code == (409 if scope == "publication" else 403)
    finals = (
        portal.get(
            "/api/audit",
            headers=admin,
            params={
                "asset_id": asset["id"],
                "action": "publish" if scope == "publication" else "approve",
            },
        )
        .raise_for_status()
        .json()
    )
    assert len(finals) == 1
    final = current()
    assert (final["published"] if scope == "publication" else final["status"] == "approved") == trace[
        -1
    ]["joined"]


@pytest.mark.parametrize(
    "observe,case",
    [
        pytest.param(
            True, "lateTest", id="observed", marks=pytest.mark.case_detail("計算中に期限切れを閲覧する")
        ),
        pytest.param(
            False,
            "unobservedTest",
            id="unobserved",
            marks=pytest.mark.case_detail("計算後に初めて回答を閲覧する"),
        ),
    ],
)
def test_deadline(monkeypatch, observe, case):
    """期限前に起動したワーカーが遅れて完了しても失敗結果が保存される。"""
    trace = states("jobdeadline." + case)
    clock = [100]
    rows = {}
    table, worker = Mock(), Mock()
    monkeypatch.setattr(jobs, "time", lambda: clock[0])
    monkeypatch.setattr(jobs, "table", lambda: table)
    monkeypatch.setattr(jobs, "lambda_client", lambda: worker)
    monkeypatch.setenv("CHAT_WORKER", "worker")
    table.get_item.side_effect = lambda Key, **kwargs: {"Item": rows.get(Key["pk"])}
    table.put_item.side_effect = lambda Item, **kwargs: rows.update({Item["pk"]: Item})

    def update(Key, ExpressionAttributeValues, ConditionExpression, **kwargs):
        row = rows[Key["pk"]]
        if "attribute_not_exists(#result)" in ConditionExpression and "result" in row:
            raise ClientError({"Error": {"Code": "ConditionalCheckFailedException"}}, "UpdateItem")
        row["result"] = ExpressionAttributeValues[":result"]

    table.update_item.side_effect = update
    actor = Actor("利用者", frozenset(), frozenset(), False, False)
    jobs.submit("検索", actor, "question")
    event = json.loads(worker.invoke.call_args.kwargs["Payload"])

    def answer(*args):
        clock[0] = rows[event["key"]]["deadline"]
        if observe:
            assert jobs.status(actor.subject, "question")["kind"] == trace[3]["result"]
        return {"kind": "catalog"}

    answer_model = Mock(side_effect=answer)
    monkeypatch.setattr(jobs, "ask", answer_model)
    jobs.handler(event, None)
    answer_model.assert_called_once()
    assert jobs.status(actor.subject, "question")["kind"] == trace[-1]["result"]
    assert json.loads(rows[event["key"]]["result"]) == jobs.FAILED


def test_registration_retry(portal, monkeypatch):
    """S3保存後のコミット失敗を経ても、同じ登録の再送で商品・仕様・監査が一件ずつ対応する。"""
    from app.integrations import spec_archive

    trace = states("specwrite.retryTest")
    owner = headers(portal, "provider")
    objects = {}
    s3 = Mock()

    def put_object(Key, Body, IfNoneMatch, **kwargs):
        assert IfNoneMatch == "*"
        if Key in objects:
            raise ClientError({"Error": {"Code": "PreconditionFailed"}}, "PutObject")
        objects[Key] = Body

    s3.put_object.side_effect = put_object
    monkeypatch.setenv("SPEC_BUCKET", "test")
    monkeypatch.setattr(spec_archive.boto3, "client", lambda name: s3)

    def fail(db):
        assert len(objects) == 1
        raise OperationalError("commit", {}, OSError("保存失敗"))

    with monkeypatch.context() as patch:
        patch.setattr(Session, "commit", fail)
        assert portal.post("/api/apis", headers=owner, json=FORM).status_code == 503

    def counts():
        products = portal.get("/api/apis?inventory=true", headers=owner).raise_for_status().json()
        events = portal.get("/api/audit?action=register", headers=owner).raise_for_status().json()
        return len(objects), len(products), len(events)

    def expected(state):
        return state["objects"], state["products"], state["audits"]

    assert counts() == expected(trace[2])
    item = portal.post("/api/apis", headers=owner, json=FORM).raise_for_status().json()
    assert counts() == expected(trace[-1])
    (key,) = objects
    assert (
        key.split("/")[1] == item["id"]
        and key.endswith(".yaml")
        and yaml.safe_load(objects[key]) == FORM["spec"]
    )
    assert s3.put_object.call_count == 2
