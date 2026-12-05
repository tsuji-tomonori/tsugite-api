"""マニュアルの全手順に業務画面のE2Eを割り当て、ブラウザーでの追試結果と照合する。"""

import sys
from pathlib import Path
from xml.etree import ElementTree

from packages.frontend.src.web_app.content.guide_content import GUIDES
from tests.architecture.core.project import ROOT
from tests.architecture.core.test_case_descriptions import case_functions

BROWSER = "tests/e2e/browser/"
ARTICLE = "test_usage_guide.py::test_guide_walkthrough"
QUICK_START = "test_usage_guide.py::test_usage_guide"

# 実際の業務画面で操作・結果を確認するテストと、担当する記事の手順番号。
OPERATIONS = {
    "test_product_publication.py::test_publish_and_apply_from_product_page": {
        "apply": (1, 2, 3, 4, 5),
        "publish": (1, 2, 3, 4, 5),
    },
    "test_portal.py::test_user_flow": {
        "status": (3,),
        "invoke": (1, 2, 5),
        "publish": (5, 6),
        "review": (1, 2),
    },
    "test_requirement_flows.py::test_applicant_tracks_review": {"status": (1, 2)},
    "test_requirement_flows.py::test_withdraw_pending": {"status": (4,)},
    "test_credentials_console.py::test_credentials_console": {
        "credential": (1, 2, 3, 4),
        "keys": (1, 2, 3),
        "limits": (1, 2, 3),
        "rotate": (1, 2, 3),
    },
    "test_api_docs.py::test_openapi_key_console": {"invoke": (2, 3, 4)},
    "test_delegation_console.py::test_provider_policy_console": {
        "visibility": (1, 2, 3),
        "publish": (6,),
    },
    "test_requirement_flows.py::test_ordered_review": {"review": (2, 3)},
    "test_operation_console.py::test_person_operation_console": {"operations": (1, 2, 3)},
    "test_portal.py::test_governance_console": {
        "member": (1, 2, 3),
        "notice": (1, 2),
        "metrics": (1, 2),
        "alerts": (1, 2, 3),
    },
    "test_admin_roles.py::test_manage_admin_role": {"member": (4,)},
    "test_workspace_console.py::test_workspace_key_console": {
        "organization": (1, 2, 3, 4),
        "suspend": (1, 2, 3),
    },
    "test_requirement_flows.py::test_access_log_calendar_period": {"logs": (1,)},
    "test_requirement_flows.py::test_access_log_detail_and_support": {"logs": (3,)},
    "test_requirement_flows.py::test_release_history": {"edit": (1, 2, 3)},
    "test_requirement_flows.py::test_auditor_cross_checks_exports": {"logs": (2,), "audit": (1, 2, 3)},
}


def test_every_guide_step_has_an_operation_test():
    """記事や手順の追加、実操作テストの削除、手順番号の過不足を検出する。"""
    expected = {
        (guide.id, number) for guide in GUIDES for number in range(1, len(guide.walkthrough) + 1)
    }
    covered = {
        (key, number)
        for steps in OPERATIONS.values()
        for key, numbers in steps.items()
        for number in numbers
    }
    assert covered == expected
    for case in (*OPERATIONS, ARTICLE, QUICK_START):
        filename, name = case.split("::")
        assert name in {node.name for node in case_functions(ROOT / BROWSER / filename)}, case


def missing_passes(report: Path) -> set[str]:
    expected = {BROWSER + name for name in (*OPERATIONS, QUICK_START)}
    expected.update(f"{BROWSER}{ARTICLE}[{guide.id}]" for guide in GUIDES)
    for case in ElementTree.parse(report).iter("testcase"):
        if all(case.find(status) is None for status in ("skipped", "failure", "error")):
            identity = case.find("./properties/property[@name='nodeid']")
            if identity is not None:
                expected.discard(identity.get("value", ""))
    return expected


def test_incomplete_guide_evidence_is_rejected(tmp_path):
    """記事の成功だけでは実操作の代わりにならず、スキップ・失敗・エラー・未実行も成功に数えない。"""
    suite = ElementTree.Element("testsuite")
    for status, case_name in zip(("", "skipped", "failure", "error"), OPERATIONS, strict=False):
        case = ElementTree.SubElement(suite, "testcase")
        properties = ElementTree.SubElement(case, "properties")
        ElementTree.SubElement(properties, "property", name="nodeid", value=BROWSER + case_name)
        if status:
            ElementTree.SubElement(case, status)
    report = tmp_path / "browser.xml"
    ElementTree.ElementTree(suite).write(report)
    missing = missing_passes(report)
    passed, *others = OPERATIONS
    assert BROWSER + passed not in missing
    assert {BROWSER + name for name in others} <= missing
    assert {f"{BROWSER}{ARTICLE}[{guide.id}]" for guide in GUIDES} <= missing


def expected_guide_images() -> set[str]:
    return {
        f"{guide.id}-{number}.jpg" for guide in GUIDES for number in range(1, len(guide.walkthrough) + 1)
    }


def check_images(folder: Path) -> None:
    """全手順の原寸画像があり、HTMLの代替応答や空ファイルが含まれていないことを確認する。"""
    expected = expected_guide_images()
    assert {path.name for path in folder.iterdir()} == expected
    for name in expected:
        data = (folder / name).read_bytes()
        assert data.startswith(b"\xff\xd8\xff") and data.endswith(b"\xff\xd9"), name


if __name__ == "__main__":
    check_images(Path(sys.argv[1]).parent / "guide-screens")
    test_every_guide_step_has_an_operation_test()
    if missing := missing_passes(Path(sys.argv[1])):
        raise SystemExit("マニュアルの追試が成功していません\n" + "\n".join(sorted(missing)))
