"""採取した操作列と実装テストの実行結果を照合する。"""

import json
from xml.etree import ElementTree

import pytest

from tests.formal import sample_report
from tests.formal.sample import STEPS, trace_states


def test_sample_replay_evidence(tmp_path, monkeypatch):
    """同じseedの全操作列が正しい再生先で一度ずつ成功した場合だけ受理する。"""
    monkeypatch.setattr(sample_report, "DOMAINS", ("quota",))
    monkeypatch.setattr(sample_report, "COUNT", 2)
    driver = "packages/backend/tests/test_quint_policy.py::test_quota"
    monkeypatch.setattr(sample_report, "replay_functions", lambda root: {"quota": (driver,)})
    path = tmp_path / "replay.xml"
    suite = ElementTree.Element("testsuite", name="formal-current")

    def add(index):
        name = f"test_quota[quota.seed37-{index}]"
        case = ElementTree.SubElement(suite, "testcase", name=name)
        props = ElementTree.SubElement(case, "properties")
        ElementTree.SubElement(props, "property", name="nodeid", value=f"{driver}[quota.seed37-{index}]")
        return case

    def check():
        ElementTree.ElementTree(suite).write(path)
        sample_report.verify_samples(path, "current")

    first = add(0)
    with pytest.raises(ValueError, match="不足"):
        check()
    add(1)
    check()
    with pytest.raises(ValueError, match="対象コミット"):
        sample_report.verify_samples(path, "older")
    with monkeypatch.context() as patch:
        patch.setattr(sample_report, "replay_functions", lambda root: {"quota": ()})
        with pytest.raises(ValueError, match="再生先"):
            check()
    duplicate = add(0)
    with pytest.raises(ValueError, match="過剰"):
        check()
    suite.remove(duplicate)
    for tag in ("skipped", "error", "failure"):
        child = ElementTree.SubElement(first, tag)
        with pytest.raises(ValueError, match="成功していません"):
            check()
        first.remove(child)
    first.set("name", "test_quota[quota.seed99-0]")
    with pytest.raises(ValueError, match="実行ID"):
        check()


def test_sample_trace_integrity(tmp_path):
    """成功したモデル履歴の全操作が初期状態から順に並ぶことを確認する。"""
    model = tmp_path / "quota.qnt"
    path = tmp_path / "trace.json"
    meta = {"source": str(model), "status": "ok"}
    states = [{"#meta": {"index": i}, "calls": i} for i in range(STEPS + 1)]
    path.write_text(json.dumps({"#meta": meta, "states": states}))
    assert trace_states(path, model) == [{"calls": i} for i in range(STEPS + 1)]
    for invalid in (states[:-1], [states[0], *states[:-1]], states[::-1]):
        path.write_text(json.dumps({"#meta": meta, "states": invalid}))
        with pytest.raises(ValueError, match="連続した履歴"):
            trace_states(path, model)
    for invalid_meta in ({**meta, "status": "error"}, {**meta, "source": "other.qnt"}):
        path.write_text(json.dumps({"#meta": invalid_meta, "states": states}))
        with pytest.raises(ValueError, match="指定モデル"):
            trace_states(path, model)
