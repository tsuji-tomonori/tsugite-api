"""受入条件の名簿と双方向追跡の登録状況を照合する。"""

from copy import deepcopy
from dataclasses import replace
from xml.etree import ElementTree

import pytest

from packages.tools.design.obligation_inventory import assertions, current_inventory, inventory
from packages.tools.design.obligation_trace import ADMIN, HANDOFF
from packages.tools.design.requirement_model import REQUIREMENTS
from tests.support import obligation_graph as graph


def test_inventory_lists_conditions_without_claims_and_rejects_invalid_registrations():
    """未登録の条件を残し、未分類、孤立、重複をそれぞれ拒否する。"""
    roster = ("REQ-001/AC-01", "REQ-001/AC-02")
    first, second = roster
    methods = ((first, "model", ("sample",)), (second, "unit", ("other",)))
    claim = (first, "claim", "sample")
    result = inventory(roster, methods, (claim,), {"sample": ("layer",)})
    assert result["claim_to_condition"] == {"claim": first}
    assert [row["trace_registration"] for row in result["conditions"]] == [
        "registered",
        "unregistered",
    ]
    assert result["conditions"][0]["cross_layer_obligations"] == ["layer"]
    with pytest.raises(ValueError, match="未定義"):
        inventory(roster, methods[:1], (), {})
    with pytest.raises(ValueError, match="名簿.*重複"):
        inventory((*roster, first), methods, (), {})
    with pytest.raises(ValueError, match="重複"):
        inventory(roster, (*methods, methods[0]), (), {})
    with pytest.raises(ValueError, match="孤立"):
        inventory(roster, methods, (("orphan", "claim", "sample"),), {})
    with pytest.raises(ValueError, match="重複"):
        inventory(roster, methods, (claim, claim), {})
    with pytest.raises(ValueError, match="モデルの参照"):
        inventory(roster, methods, ((second, "claim", "sample"),), {})


def test_current_inventory_keeps_both_existing_traces():
    """正本から生成した一覧に重点二条件の逆引きを載せ、ほかの全条件も観測先まで結ぶ。"""
    result = current_inventory()
    rows = {row["condition"]: row for row in result["conditions"]}
    for condition in ("REQ-066/AC-01", "REQ-027/AC-01"):
        assert rows[condition]["claim_ids"]
        for identifier in rows[condition]["claim_ids"]:
            assert result["claim_to_condition"][identifier] == condition
    assert all(row["trace_registration"] == "registered" for row in rows.values())
    expected = {
        f"{r.identifier}/{c.key}/{t}"
        for r in REQUIREMENTS
        for c in r.conditions
        for o in c.observations
        for t in o.targets
    }
    assert result["claims"].keys() == expected
    assert result["claims"][ADMIN.identifier]["success"] == ADMIN.success
    assert result["claims"][HANDOFF.identifier]["required_assertions"] == list(HANDOFF.assertions)
    assert all(c["tests"] and c["assumptions"] and c["limit"] for c in result["claims"].values())
    with pytest.raises(ValueError, match="仮定"):
        assertions(focus=(replace(ADMIN, assumptions=""),))
    with pytest.raises(ValueError, match="重点条件"):
        assertions(focus=(replace(HANDOFF, condition=ADMIN.condition),))


def test_obligation_denominator_rejects_replacement():
    """条件、表、操作、移行、検証先の件数を保った置換と同じ関数内の検査式削除を検出する。"""
    scope = {
        "requirements": ["REQ-001"],
        "conditions": ["REQ-001/AC-01"],
        "claims": ["REQ-001/AC-01/transferTest"],
        "models": ["transferTest"],
        "operations": {"transfer": {"sql": ["U table change"]}},
        "tables": {"table": {"primary": ["key"]}},
        "revisions": {"001": "table"},
        "tests": {"test_transfer": "移管を確認する"},
        "assertions": {"test_transfer": 2},
    }
    assert graph.compare(scope, deepcopy(scope)) == {}
    for name in (
        "requirements",
        "conditions",
        "claims",
        "models",
        "operations",
        "tables",
        "revisions",
        "tests",
    ):
        after = deepcopy(scope)
        old = next(iter(scope[name]))
        after[name] = {"replacement": {}} if isinstance(scope[name], dict) else ["replacement"]
        with pytest.raises(ValueError, match=f"{name}/{old}"):
            graph.compare(scope, after)
    after = deepcopy(scope)
    after["operations"]["transfer"]["sql"] = []
    with pytest.raises(ValueError, match="effects/transfer U table change"):
        graph.compare(scope, after)
    after = deepcopy(scope)
    after["assertions"]["test_transfer"] = 1
    with pytest.raises(ValueError, match="検査式"):
        graph.compare(scope, after)
    assert graph.compare(scope, after, "検査式変更：test_transfer 同じ条件の二重検査を統合") == {
        "assertions/test_transfer": "同じ条件の二重検査を統合"
    }
    after["assertions"]["test_transfer"] = 0
    with pytest.raises(ValueError, match="検査式"):
        graph.compare(scope, after, "検査式変更：test_transfer 検査を省略")


def test_obligation_graph_requires_executed_assertions(tmp_path):
    """成功ケースに同じ実装の検査式を要求し、異なる版・空の結果・スキップ・重複を通さない。"""
    source = tmp_path / "REQ-027.xml"
    root = ElementTree.Element("testsuite")
    case = ElementTree.SubElement(root, "testcase")
    props = ElementTree.SubElement(case, "properties")
    for name, value in (("nodeid", "test.py::test_invoke"), ("source_commit", "current")):
        ElementTree.SubElement(props, "property", name=name, value=value)
    ElementTree.ElementTree(root).write(source)
    with pytest.raises(ValueError, match="検査式"):
        graph.observed_cases(source, "current")
    expression = "count == 0\tcount=0\t1"
    ElementTree.SubElement(props, "property", name="assertion", value=expression)
    ElementTree.ElementTree(root).write(source)
    assert graph.observed_cases(source, "current") == {"test.py::test_invoke": [expression]}
    with pytest.raises(ValueError, match="実装SHA"):
        graph.observed_cases(source, "old")
    for tag in ("skipped", "error", "failure"):
        flag = ElementTree.SubElement(case, tag)
        ElementTree.ElementTree(root).write(source)
        with pytest.raises(ValueError, match="未完了"):
            graph.observed_cases(source, "current")
        case.remove(flag)
    root.append(deepcopy(case))
    ElementTree.ElementTree(root).write(source)
    with pytest.raises(ValueError, match="重複"):
        graph.observed_cases(source, "current")

    node = "test.py::test_invoke"
    images = {node: {("before.png",), ("after.png",)}}
    for entry, shot in zip(root, ("before.png", "after.png"), strict=True):
        ElementTree.SubElement(entry, "required-image", name=shot)
    ElementTree.ElementTree(root).write(source)
    assert graph.observed_cases(source, "current", images) == {node: [expression]}
    for names in ({node: {("before.png",)}}, {node: images[node] | {("more.png",)}}):
        try:
            graph.observed_cases(source, "current", names)
        except ValueError as error:
            assert "過不足" in str(error)
        else:
            assert False, "[required-screen-set]"
    root[1].find("./properties/property[@name='assertion']").set("value", "count == 1\tcount=1\t1")
    ElementTree.ElementTree(root).write(source)
    with pytest.raises(ValueError, match="検査式が不一致"):
        graph.observed_cases(source, "current", images)


def test_graph_connects_actual_sql_and_detects_omissions():
    """取消のSQLと検査式を逆引きし、別の式・別の仮定・他の試験による代用を拒否する。"""
    claims = {
        k: v
        for k, v in current_inventory()["claims"].items()
        if k in (ADMIN.identifier, HANDOFF.identifier)
    }
    inventory = {"claims": claims}
    scope = {
        "tests": {c["tests"][0]: "受入" for c in claims.values()},
        "claims": list(claims),
        "models": [ADMIN.case, HANDOFF.case],
        "tables": {
            "access_rights": {
                "columns": ["status"],
                "primary": ["id"],
                "unique": [],
                "indexes": [],
                "checks": [],
                "foreign": [],
            }
        },
        "operations": {},
        "revisions": {"001": {"file": "migration.py", "tables": ["access_rights"]}},
    }
    traces = {}
    results = {}
    for claim in (ADMIN, HANDOFF):
        key = claim.identifier
        node = claims[key]["tests"][0]
        results[key.split("/")[0]] = {node: [f"{a}\t\t1" for a in claim.assertions]}
        traces[key] = {
            "sql": [{"origin": "test.py:1", "sql": "SELECT id FROM " + claim.table}],
            "detection": "200",
            "mutation": claim.case,
        }
    direct, evidence, roles = graph.connect(scope, inventory, results)
    reverse = graph.index_graph(scope, inventory, direct, evidence, traces)
    assert reverse["SQL SELECT id FROM access_rights"] == [HANDOFF.identifier]
    assert reverse["access_rights.status"] == reverse["revision 001"] == [HANDOFF.identifier]
    assert reverse["assert " + HANDOFF.assertions[1]] == [HANDOFF.identifier]
    assert reverse[ADMIN.assumptions] == [ADMIN.identifier]
    assert set(roles.values()) == {"受入条件の直接観測"}
    scope["operations"]["invoke"] = {"tests": ["test_unrelated.py::test_other"]}
    with pytest.raises(ValueError, match="invoke.*逆引き"):
        graph.index_graph(scope, inventory, direct, evidence, traces)
    scope["operations"]["invoke"]["tests"] = [claims[HANDOFF.identifier]["tests"][0].partition("[")[0]]
    assert graph.index_graph(scope, inventory, direct, evidence, traces)["invoke"] == [
        HANDOFF.identifier
    ]
    traces[ADMIN.identifier]["sql"] = []
    with pytest.raises(ValueError, match="REQ-066.*発行SQL"):
        graph.index_graph(scope, inventory, direct, evidence, traces)
    node = claims[HANDOFF.identifier]["tests"][0]
    results["REQ-027"][node].pop(1)
    with pytest.raises(ValueError, match="REQ-027.*upstream"):
        graph.connect(scope, inventory, results)
    with pytest.raises(ValueError, match="必須ケース"):
        graph.connect(scope, inventory, {})
    for attr in ("assumptions", "limit"):
        damaged = deepcopy(inventory)
        damaged["claims"][ADMIN.identifier][attr] = None
        with pytest.raises(ValueError, match="REQ-066.*未証明"):
            graph.connect(scope, damaged)
    del scope["tests"][node]
    with pytest.raises(ValueError, match="未収集"):
        graph.connect(scope, inventory)
