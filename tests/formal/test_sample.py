"""採取した操作列と実装テストの実行結果を照合する。"""

from xml.etree import ElementTree

import pytest

from tests.formal import sample_report


def test_sample_replay_evidence(tmp_path, monkeypatch):
    """同じseedの全操作列が正しい再生先で一度ずつ成功した場合だけ受理する。"""
    monkeypatch.setattr(sample_report, "DOMAINS", ("quota",))
    monkeypatch.setattr(sample_report, "COUNT", 2)
    driver = "packages/backend/tests/test_quint_policy.py::test_quota"
    monkeypatch.setattr(sample_report, "replay_functions", lambda root: {"quota": (driver,)})
    path = tmp_path / "replay.xml"
    suite = ElementTree.Element("testsuite")

    def add(index):
        name = f"test_quota[quota.seed37-{index}]"
        case = ElementTree.SubElement(suite, "testcase", name=name)
        props = ElementTree.SubElement(case, "properties")
        ElementTree.SubElement(props, "property", name="nodeid", value=f"{driver}[quota.seed37-{index}]")
        return case

    def check():
        ElementTree.ElementTree(suite).write(path)
        sample_report.verify_samples(path)

    first = add(0)
    with pytest.raises(ValueError, match="不足"):
        check()
    add(1)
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
