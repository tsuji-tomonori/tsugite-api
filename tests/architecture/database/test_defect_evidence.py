"""重要なSQL・DDL・移行の欠陥が、目的の観測に限って検出されることを確かめる。"""

from app.apis.discover import apply
from sqlalchemy import select
from sqlalchemy.orm import Session
from tsugite_db.models import Access, Asset
from tsugite_db.session import engine

from packages.backend.tests.conftest import contract_cache as contract_cache
from packages.backend.tests.conftest import portal as portal
from tests.support.catalog import FORM, headers, publish_asset


def test_conflicting_product_edit(portal, monkeypatch):
    """申請を判定した後に別接続が条件の版を進めたら、申請を確定せず先行した更新を残す。"""
    owner, user = headers(portal, "provider"), headers(portal, "consumer")
    key = portal.post("/api/apis", headers=owner, json=FORM).raise_for_status().json()["id"]
    url = "/api/apis/" + key
    publish_asset(portal, url, owner).raise_for_status()
    versions = []
    submit = apply.submission

    def edit_offer(asset, data, actor):
        decision = submit(asset, data, actor)
        with Session(engine()) as writer, writer.begin():
            concurrent = writer.get_one(Asset, key)
            assert concurrent.revision == asset.revision
            concurrent.revision += 1
            versions.append(concurrent.revision)
        return decision

    monkeypatch.setattr(apply, "submission", edit_offer)
    response = portal.post(
        url + "/requests",
        headers=user,
        json={"project": "finance", "environment": "sandbox", "reason": "版の競合"},
    )
    assert response.status_code == 409, "[offer-revision]"
    assert "利用条件が変更" in response.text
    with Session(engine()) as reader:
        assert versions == [reader.get_one(Asset, key).revision]
        assert reader.scalars(select(Access)).all() == []


def test_only_target_assertion_kills_mutation(monkeypatch, tmp_path):
    """指定の失敗だけを検出とし、別の検査式、構文・準備失敗、時間切れや未判定を区別する。"""
    import subprocess
    from xml.etree import ElementTree

    from tests.support import defect_evidence as defects

    mutation = defects.mandatory()[defects.CONTROL]

    def result(code=1, error=""):
        return subprocess.CompletedProcess(["pytest"], code, "", error)

    case = ElementTree.Element("testcase")
    properties = ElementTree.SubElement(case, "properties")
    node = ElementTree.SubElement(properties, "property", name="nodeid", value=mutation.test)
    assert defects.classify(result(0), [case], mutation) == "passed"
    assert defects.classify(result(2, "SyntaxError: invalid"), [], mutation) == "syntax"
    assert defects.classify(result(2), [], mutation) == "setup"
    assert defects.classify(result(1), [case], mutation) == "unexpected-error"
    for tag, expected in (("error", "setup"), ("skipped", "skipped")):
        child = ElementTree.SubElement(case, tag)
        assert defects.classify(result(), [case], mutation) == expected
        case.remove(child)
    report = ElementTree.SubElement(case, "failure", message="AssertionError: [someone-else]")
    assert defects.classify(result(), [case], mutation) == "other-assertion", "[unrelated-assertion]"
    report.set("message", f"AssertionError: [{mutation.observation}]")
    assert defects.classify(result(), [case], mutation) == "detected"
    assert defects.classify(result(), [case, case], mutation) == "unknown"
    node.set("value", "test_foreign")
    assert defects.classify(result(), [case], mutation) == "unknown"

    def hang(*args):
        raise subprocess.TimeoutExpired("pytest", 120)

    monkeypatch.setattr(defects, "run_test", hang)
    assert defects.attempt(tmp_path, mutation) == ("timeout", {})


def test_required_defect_evidence():
    """必須変異の省略、検査式の削除、SQL差分の欠落とPR・定期CIの実行漏れを検出する。"""
    import json
    from pathlib import Path

    import pytest
    import yaml

    from tests.support.defect_evidence import (
        CONTROL,
        SQL_CHANGES,
        assertion,
        inspect_change,
        mandatory,
        verify,
    )

    results = {}
    for name, mutation in mandatory().items():
        before, after = SQL_CHANGES.get(name, ("SELECT ?", "SELECT ?"))
        if mutation.observation == "publication-rollback":
            before = "ROLLBACK UPDATE assets SET | INSERT INTO spec_releases"
            after = "COMMIT UPDATE assets SET"
        normal, changed = {f"{before} ": 1}, {f"{after} ": 1}
        results[name] = {
            "baseline": "passed",
            "outcome": "detected",
            "classification": "必須非等価",
            "test": mutation.test,
            "observation": mutation.observation,
            "source": mutation.source,
            "assertion": assertion(mutation),
            "normal": normal,
            "mutated": changed,
            "difference": inspect_change(name, normal, changed),
        }
    results[CONTROL]["without_assertion"] = "survived"
    data = {"commit": "head", "results": results}
    verify(data, "head")
    with pytest.raises(ValueError, match="SHA"):
        verify(data, "old")
    with pytest.raises(ValueError, match="必須変異"):
        verify({"commit": "head", "results": {}}, "head")
    for bad in (
        {"baseline": "skipped"},
        {"classification": "等価"},
        {"outcome": "survived"},
        {"outcome": "timeout"},
        {"without_assertion": "detected"},
        {"difference": []},
        {"mutated": results[CONTROL]["normal"]},
        {"assertion": {}},
        {"observation": "wrong"},
    ):
        weakened = json.loads(json.dumps(data))
        weakened["results"][CONTROL].update(bad)
        try:
            verify(weakened, "head")
        except ValueError as exc:
            assert CONTROL in str(exc)
        else:
            assert False, "[mandatory-defect]"
    for name in ("check", "main-quality"):
        jobs = yaml.safe_load(Path(f".github/workflows/{name}.yml").read_text())["jobs"]
        steps = [
            step
            for job in jobs.values()
            for step in job.get("steps", [])
            if "python -m tests.support.defect_evidence artifacts/formal/tables/defects.json"
            in step.get("run", "")
        ]
        assert len(steps) == 1 and "if" not in steps[0] and not steps[0].get("continue-on-error")
