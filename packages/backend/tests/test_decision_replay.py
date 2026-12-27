"""管理者交代と受信中の取消を実際のポータルに送り、各段階で三者の結果を照合する。"""

import pytest

from tests.support.business_examples import reference
from tests.support.decision_coverage import sequences
from tests.support.decision_replay import SCENARIOS, administrators, compare, from_model, grants


@pytest.mark.parametrize(
    "scenario",
    [
        pytest.param(
            "handover",
            id="handover",
            marks=pytest.mark.case_detail("最後の一人を守って二人目に引き継ぐ"),
        ),
        pytest.param(
            "interrupt",
            id="interrupt",
            marks=pytest.mark.case_detail("受信中に取り消して転送を拒否する"),
        ),
        pytest.param(
            "control",
            id="control",
            marks=pytest.mark.case_detail("掲載終了後も有効な利用権では転送する"),
        ),
    ],
)
def test_business_examples(portal, monkeypatch, request, scenario):
    """同じ操作列で応答、業務行の状態・変更件数と転送回数がモデルおよび独立した業務例に一致する。"""
    claim, _, examples = SCENARIOS[scenario]
    model = from_model(scenario)
    assert len(examples) == len(model) > 0, "[operation-count]"
    if scenario == "handover":
        perform = administrators(portal)
    else:
        assert tuple(value for _, value in examples) == reference([op for op, _ in examples]), (
            "[example-input]"
        )
        perform = grants(portal, monkeypatch)
    for index, ((operation, predicted), (specified, expected)) in enumerate(
        zip(model, examples, strict=True), 1
    ):
        assert operation == specified, "[operation-order]"
        observed = perform(operation)
        compare(request.node, claim, index, operation, predicted, observed, expected)


def test_permission_influences(request):
    """各呼出条件と合流・自己承認の各条件が実際に単独で判断を変える組を得られる。"""
    import json
    from types import SimpleNamespace

    from app.authorization.invocation import permits_access_right
    from app.core.auth import Actor
    from app.core.publication import reviewer
    from app.core.workspace import private_project

    from tests.support.decision_coverage import AXES, CALL, matrix, mcdc

    for condition in AXES:
        seen = {}
        for flags, expected in matrix(condition):
            if condition == CALL:
                approved, member, personal, audience, stopped = flags
                project = private_project("person") if personal else "shared"
                actor = Actor(
                    "person", frozenset([project] if member else []), frozenset(), False, False
                )
                asset = SimpleNamespace(
                    id="item",
                    owner="owner",
                    policy=json.dumps({"visibility": "all" if audience else "restricted"}),
                )
                actual = permits_access_right(
                    asset, project, actor, approved=approved, organization_stopped=stopped
                )
            else:
                first, second, required, member, applicant, finished = flags
                actor = Actor("person", frozenset(["last"] if member else []), frozenset(), False, False)
                progress = {
                    "flow": [
                        {"after": [], "reviewer": "admin"},
                        {"after": [], "reviewer": "admin"},
                        {"after": [0, 1], "reviewer": "member/last"},
                    ],
                    "skipped": [] if required else [1],
                    "completed": [i for i, value in enumerate((first, second, finished)) if value],
                    "departments": [],
                    "applicant": "person" if applicant else "other",
                }
                asset = SimpleNamespace(owner="owner", publication_request=json.dumps(progress))
                actual = reviewer(asset, actor)
            assert actual is expected, "[decision-cell]"
            seen[flags] = actual
            request.node.user_properties.append(("decision", json.dumps([condition, flags, actual])))
        assert set(mcdc(condition, seen)) == set(AXES[condition]), "[decision-pairs]"


def test_deadline_and_grant(portal, monkeypatch, request):
    """終了日時の直前・一致・直後で、利用権があれば200から410になり、なければ常に403となる。"""
    import json
    from datetime import UTC, datetime, timedelta

    from app.apis.consumer import gateway
    from app.core import version_lifecycle
    from sqlalchemy.orm import Session
    from starlette.responses import Response
    from tsugite_db.models import Asset
    from tsugite_db.session import engine

    from tests.support.catalog import approved, headers, invocation_headers
    from tests.support.decision_coverage import boundaries

    owner, user = (headers(portal, name) for name in ("provider", "consumer"))
    key, _, path = approved(portal, owner, user)
    token = invocation_headers(portal, user)
    deadline = datetime(2035, 5, 1, tzinfo=UTC)
    with Session(engine()) as db, db.begin():
        db.get_one(Asset, key).retirements = json.dumps(
            {
                env: {"ends_at": deadline.isoformat(), "successor": "successor"}
                for env in ("production", "sandbox")
            }
        )
    calls = []

    def dispatch(binding, method, endpoint, query, body, metadata):
        calls.append(endpoint)
        return Response(status_code=200 if endpoint == "/items" else 502)

    seen = {}
    monkeypatch.setattr(gateway, "dispatch", dispatch)
    for tick in (-1, 0, 1):
        instant = deadline + timedelta(microseconds=tick)
        monkeypatch.setattr(version_lifecycle, "now", lambda moment=instant: moment)
        for entitled, url in ((True, path), (False, path.replace("/sandbox/", "/production/"))):
            before = len(calls)
            status = portal.get(url, headers=token).status_code
            assert status == (403 if not entitled else 200 if tick < 0 else 410), "[expiry-status]"
            assert len(calls) - before == int(entitled and tick == -1), "[expiry-upstream]"
            seen[entitled, tick] = status
            request.node.user_properties.append(("deadline", json.dumps([entitled, tick, status])))
    assert len(boundaries(seen)) == 6, "[expiry-boundaries]"


@pytest.mark.parametrize(
    "path",
    [
        pytest.param(
            path,
            id="-".join(path),
            marks=pytest.mark.case_detail(
                "利用権を申請して二つの連続操作の応答と行を確認する " + " → ".join(path)
            ),
        )
        for path in sequences()
    ],
)
def test_adjacent_transitions(portal, monkeypatch, request, path):
    """申請から取消までの連続操作で拒否・競合・応答異常を含む各段階の状態と上流の回数を確認する。"""
    import json
    from dataclasses import asdict

    from tests.support.decision_coverage import EDGES

    perform = grants(portal, monkeypatch)
    state = "absent"
    for operation in path:
        expected = EDGES[state][operation]
        observed = perform(operation)
        assert observed == expected, "[adjacent-transition]"
        request.node.user_properties.append(
            ("transition", json.dumps({"operation": operation, "observed": asdict(observed)}))
        )
        state = expected.stored
