"""開発要件の検査登録と実行結果が一致した場合だけ、ルールを完了と判定する。"""

import ast
import subprocess
from pathlib import Path

import pytest

from packages.tools.testing import dev_rules


@pytest.mark.parametrize(
    ("result", "passed", "evidence"),
    (
        pytest.param(
            "pass",
            True,
            "合格 2 件",
            id="pass",
            marks=pytest.mark.case_detail("同じ検査の正常な2例を合格2件として記録する。"),
        ),
        pytest.param(
            "skip",
            False,
            "test_result[second]（未実行：利用できない）",
            id="skip",
            marks=pytest.mark.case_detail(
                "1例がスキップされた検査は未実行の理由を記録して不合格とする。"
            ),
        ),
        pytest.param(
            "error",
            False,
            "test_result[second]（エラー：準備に失敗）",
            id="error",
            marks=pytest.mark.case_detail("準備中のエラーを通常のアサーション失敗と区別する。"),
        ),
        pytest.param(
            "failure",
            False,
            "test_result[second]（失敗：期待と不一致）",
            id="failure",
            marks=pytest.mark.case_detail("1例でも期待と異なれば、最初の理由を記録して不合格とする。"),
        ),
        pytest.param(
            "missing",
            False,
            "未収集",
            id="missing",
            marks=pytest.mark.case_detail(
                "別の検査が成功しても、登録した検査が見つからなければ不合格とする。"
            ),
        ),
        pytest.param(
            "no-target",
            True,
            "適用対象なし（検査対象 0 件）",
            id="no-target",
            marks=pytest.mark.case_detail("適用対象が0件の検査を実例の合格と区別して記録する。"),
        ),
    ),
)
def test_development_rule_results(tmp_path, result, passed, evidence):
    """登録した全検査の成功を必要とし、失敗・スキップ・未収集を証跡に区別して残す。"""
    file = "tests/test_example.py"
    node, control = f"{file}::test_result", f"{file}::test_control"
    item = dev_rules.Rule(
        "DEV-001",
        Path("docs/dev-rules/testing/実行結果を一致させる.md"),
        "実行結果が一致する。",
        (node, control),
        "testing",
        "実行結果を一致させる",
        "対象の検証結果。",
        "別の結果を合格と取り違えないためです。",
        None,
    )

    def case(name, contents=""):
        return f'<testcase file="{file}" name="{name}">{contents}</testcase>'

    second = {
        "pass": "",
        "skip": '<skipped message="利用できない"/>',
        "error": '<error message="準備に失敗"/>',
        "failure": '<failure message="期待と不一致&#10;2行目は本文に残さない"/>',
    }
    cases = case("test_control")
    if result in second:
        cases += case("test_result[first]") + case("test_result[second]", second[result])
    elif result == "no-target":
        cases += case("test_result", '<properties><property name="対象件数" value="0"/></properties>')
    xml = tmp_path / "out.xml"
    xml.write_text(f"<testsuite>{cases}</testsuite>", encoding="utf-8")
    actual_passed, report = dev_rules.summarize([item], xml, "abc")
    line = f"- `python -m pytest {node}` → {evidence}"
    assert (actual_passed, line in report.splitlines()) == (passed, True), (
        f"[development-results-{result}] {actual_passed=} {report=}"
    )
    assert f"- `python -m pytest {control}` → 合格 1 件" in report.splitlines()
    assert "## DEV-001　実行結果を一致させる" in report and "`abc`" in report


def test_development_rule_registration(tmp_path, monkeypatch):
    """開発要件の欠番、分類・対象・理由や数値の根拠の欠落、索引や参照の破損を拒否する。"""
    source = tmp_path / "test_example.py"
    source.write_text("def test_value():\n    assert 1 + 2 == 3\n")
    check = "test_example.py::test_value"
    good = ("DEV-001", "演算結果が一致する。", (check,))
    detail = (
        "DEV-001",
        "testing",
        "演算結果を一致させる",
        "テスト用の演算関数。",
        "誤った値を後続の計算へ渡さないためです。",
        None,
    )
    items = dev_rules.rules(tmp_path, [good], [detail])
    (item,) = items
    assert item.identifier == "DEV-001"
    assert item.title == "演算結果を一致させる"
    assert item.path == Path("docs/dev-rules/testing/演算結果を一致させる.md")
    path = tmp_path / item.path
    dev_rules.rule_pages(tmp_path, items, write=True)
    dev_rules.rule_pages(tmp_path, items)
    content = path.read_text(encoding="utf-8")
    assert content.startswith("# 演算結果を一致させる\n")
    assert "`DEV-001`" in content
    assert "## 対象\n\nテスト用の演算関数。" in content
    assert "## なぜ必要か\n\n誤った値を後続の計算へ渡さないためです。" in content
    assert "## 判定ツール" in content and "## 数値の根拠" not in content
    main_index = tmp_path / "docs/dev-rules/README.md"
    index = path.parent / "README.md"
    assert "[テスト・品質・CI](testing/README.md)" in main_index.read_text()
    assert "%E6%BC%94" in index.read_text()
    index.unlink()
    with pytest.raises(ValueError, match="testing/README.md"):
        dev_rules.rule_pages(tmp_path, items)
    dev_rules.rule_pages(tmp_path, items, write=True)
    main_index.write_text(main_index.read_text().replace("testing/README.md", "another/README.md"))
    with pytest.raises(ValueError, match="docs/dev-rules/README.md"):
        dev_rules.rule_pages(tmp_path, items)
    dev_rules.rule_pages(tmp_path, items, write=True)
    path.write_text("手編集")
    with pytest.raises(ValueError, match="再生成"):
        dev_rules.rule_pages(tmp_path, items)
    path.unlink()
    with pytest.raises(ValueError, match="再生成"):
        dev_rules.rule_pages(tmp_path, items)

    def rejection(func, *args):
        try:
            func(*args)
        except ValueError as error:
            return str(error)
        return ""

    for definition, expected, observation in (
        ((*good[:2], (check, check)), "同じ検査が重複", "duplicate"),
        ((*good[:2], ("missing.py::test_value",)), "missing.py::test_value", "broken-file"),
        (("DEV-002", *good[1:]), "DEV-002: 固定IDの欠落", "missing-id"),
    ):
        reason = rejection(dev_rules.rules, tmp_path, [definition], [(definition[0], *detail[1:])])
        assert expected in reason, f"[development-registration-{observation}] {reason!r}"
    for position, invalid, diagnosis in (
        (1, "不明な分類", "分類"),
        (3, "", "対象と理由"),
        (4, " ", "対象と理由"),
    ):
        record = list(detail)
        record[position] = invalid
        with pytest.raises(ValueError, match=diagnosis):
            dev_rules.rules(tmp_path, [good], [record])
    with pytest.raises(ValueError, match="掲載情報がありません"):
        dev_rules.rules(tmp_path, [good], [])
    with pytest.raises(ValueError, match="正本にない掲載情報"):
        dev_rules.rules(tmp_path, [good], [detail, ("DEV-002", *detail[1:])])
    with pytest.raises(ValueError, match="掲載情報が重複"):
        dev_rules.rules(tmp_path, [good], [detail, detail])
    for invalid in ("DEV-001", "001", "../別の場所", "先頭\n次の行"):
        with pytest.raises(ValueError, match="ファイル名"):
            dev_rules.rules(tmp_path, [good], [(*detail[:2], invalid, *detail[3:])])
    with pytest.raises(ValueError, match="検査手段でなく守る条件"):
        dev_rules.rules(tmp_path, [good], [(*detail[:2], "演算結果の違いを検出する", *detail[3:])])
    with pytest.raises(ValueError, match="ファイル名が重複"):
        dev_rules.rules(
            tmp_path,
            [good, ("DEV-002", *good[1:])],
            [detail, ("DEV-002", *detail[1:])],
        )
    with pytest.raises(ValueError, match="固定ID"):
        dev_rules.rules(tmp_path, [good, good], [detail])
    number = ("DEV-001", "実行を90秒で打ち切る。", (check,))
    with pytest.raises(ValueError, match="数値の根拠"):
        dev_rules.rules(tmp_path, [number], [detail])
    numerical = (
        "現行の試験環境に合わせた時間の上限です。",
        (("根拠", "https://example.invalid/rules"),),
    )
    quantified = dev_rules.rules(tmp_path, [number], [(*detail[:-1], numerical)])
    quantified_content = dev_rules.rule_documents(quantified)[quantified[0].path]
    assert (
        "## 数値の根拠" in quantified_content
        and "[根拠](https://example.invalid/rules)" in quantified_content
    )
    with pytest.raises(ValueError, match="数値の理由と参照資料"):
        dev_rules.rules(tmp_path, [number], [(*detail[:-1], ("測定結果", ()))])
    dev_rules.rule_pages(tmp_path, items, write=True)
    stale = path.parent.parent / path.name
    stale.touch()
    with pytest.raises(ValueError, match="正本にない"):
        dev_rules.rule_pages(tmp_path, items, write=True)
    stale.unlink()
    monkeypatch.setattr(dev_rules, "rules", lambda root: items)

    def git(*args):
        return subprocess.check_output(
            ["git", "-c", "user.name=test", "-c", "user.email=test@example.invalid", *args],
            cwd=tmp_path,
            text=True,
        ).strip()

    git("init", "-q")
    canonical = tmp_path / dev_rules.CANONICAL_SOURCE
    canonical.parent.mkdir(parents=True)
    canonical.write_text(f"DEVELOPMENT_RULES = {(good,)!r}\n", encoding="utf-8")
    legacy = tmp_path / "dev-rule/DEV-001.md"
    legacy.parent.mkdir()
    legacy.touch()
    reason = rejection(dev_rules.rule_pages, tmp_path, items)
    assert reason == "dev-rule: 旧配置の開発要件は残せません", (
        f"[development-registration-legacy] {reason!r}"
    )
    git("add", "--", dev_rules.CANONICAL_SOURCE, "dev-rule")
    git("commit", "-qm", "legacy")
    base = git("rev-parse", "HEAD")
    legacy.unlink()
    legacy.parent.rmdir()
    dev_rules.preserve_rule_ids(tmp_path, base, items)
    with pytest.raises(ValueError, match="DEV-001"):
        dev_rules.preserve_rule_ids(tmp_path, base, [])
    git("add", "-A")
    git("commit", "-qm", "migrate")
    migrated = git("rev-parse", "HEAD")
    dev_rules.preserve_rule_ids(tmp_path, migrated, items)
    with pytest.raises(ValueError, match="DEV-001"):
        dev_rules.preserve_rule_ids(tmp_path, migrated, [])
    monkeypatch.setattr(dev_rules, "ROOT", tmp_path)
    monkeypatch.setattr(
        "sys.argv",
        ["dev_rules", "--base", base, "--output", str(tmp_path / "results")],
    )
    assert dev_rules.main() == 0
    evidence = tmp_path / "results/results.md"
    assert evidence.is_file() and "合格 1 件" in evidence.read_text(encoding="utf-8"), (
        "[development-registration-report] 登録した検査の結果を保存する"
    )
    source.write_text("def test_other():\n    assert True\n")
    exit_code = dev_rules.main()
    report = evidence.read_text(encoding="utf-8")
    assert exit_code != 0 and f"`python -m pytest {check}` → 未収集" in report, (
        f"[development-registration-broken-node] {exit_code=} {report=}"
    )


def test_architecture_checks_have_development_rules():
    """アーキテクチャテストを追加したら、その検査に対応する完了条件を登録する。"""
    root = dev_rules.ROOT
    registered = {check for rule in dev_rules.rules(root) for check in rule.checks}
    missing = [
        f"{path.relative_to(root)}::{node.name}"
        for path in sorted((root / "tests/architecture").rglob("test_*.py"))
        for node in ast.parse(path.read_bytes()).body
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))
        and node.name.startswith("test_")
        and f"{path.relative_to(root)}::{node.name}" not in registered
    ]
    assert not missing, "対応するdev-ruleに判定ツールを登録してください：" + "、".join(missing)


@pytest.mark.parametrize(
    "root, first, second, third",
    [
        pytest.param(
            "packages/frontend/src/web_app/pages",
            "from pages.beta import detail as selected",
            "from ..gamma import detail",
            "import pages.alpha.entry as entry",
            id="frontend",
            marks=pytest.mark.case_detail(
                "配布した画面で使う短いインポート名と相対参照を結び、機能間の循環を拒否する。"
            ),
        ),
        pytest.param(
            "packages/backend/src/app/apis",
            "from app.apis.beta import detail as selected",
            "from ..gamma import detail",
            "from app.apis.alpha import entry",
            id="api",
            marks=pytest.mark.case_detail(
                "APIの完全修飾名と相対参照を結び、実際のインポート方向で循環を報告する。"
            ),
        ),
    ],
)
def test_feature_graph_reports_cycle_in_dependency_order(monkeypatch, root, first, second, third):
    """片方向の依存と同一機能内の参照を許し、別機能の循環だけを実際のインポート順に報告する。"""
    from tests.architecture.core import test_development_policy as policy

    alpha = Path(root) / "alpha/entry.py"
    beta = Path(root) / "beta/detail.py"
    gamma = Path(root) / "gamma/detail.py"
    sources = {
        alpha: ast.parse(first + "\nfrom . import helper"),
        beta: ast.parse(second),
        gamma: ast.parse("import collections"),
    }
    monkeypatch.setattr(policy, "modules", lambda area: sources if area == root else {})
    policy.test_domain_import_graph()
    sources[gamma] = ast.parse(third)
    try:
        policy.test_domain_import_graph()
    except AssertionError as error:
        assert "alpha -> beta -> gamma -> alpha" in str(error), (
            f"[feature-cycle-order] インポート順に循環を報告してください: {error}"
        )
    else:
        raise AssertionError("[feature-cycle-not-rejected] 機能間の循環参照を拒否してください")


def test_rules_with_no_current_targets_detect_violations(monkeypatch):
    """現在は対象のない決済・ワークフローにも正例と違反例を与え、実際の規則で区別する。"""
    from tests.architecture.core import test_development_policy as policy

    for check, accepted, refused, reason in (
        (
            policy.test_workflow_version,
            'sfn.StateMachine(state_machine_name="jobs-v1")',
            'sfn.StateMachine(state_machine_name="jobs")',
            "ステートマシン",
        ),
        (
            policy.test_payment_idempotency,
            'stripe.PaymentIntent.create(idempotency_key="order-1")',
            "stripe.PaymentIntent.create(amount=100)",
            "idempotency_key",
        ),
    ):
        counts = []
        for source in (accepted, refused):
            monkeypatch.setattr(
                policy, "modules", lambda *args, source=source: {Path("fixture.py"): ast.parse(source)}
            )
            if source == accepted:
                check(lambda _, value: counts.append(value))
            else:
                with pytest.raises(AssertionError, match=reason):
                    check(lambda _, value: counts.append(value))
        assert counts == [1, 1]


def test_development_lints_distinguish_concrete_edits(monkeypatch):
    """正常なコードと規則を一つ破ったコードを同じ判定に渡し、想定箇所と理由を照合する。"""
    from tests.architecture.core import test_development_policy as policy
    from tests.architecture.frontend import test_development_rules as frontend

    edits = (
        (
            policy.test_route_policy_declarations,
            "next_status = status",
            "item.status = status",
            "状態別",
        ),
        (
            policy.test_private_imports,
            "from records import public",
            "from records import _internal",
            "非公開名",
        ),
        (
            policy.test_routes_use_sdk_factory,
            "client = identity_client()",
            "client = boto3.client('sample')",
            "クライアント生成",
        ),
        (
            policy.test_loop_queries,
            "for row in rows:\n    results.append(row.id)",
            "for row in rows:\n    db.get(Model, row.id)",
            "ループの外",
        ),
        (policy.test_sql_projection, "'SELECT id FROM items'", "'SELECT * FROM items'", "列名"),
        (
            policy.test_transport_timeout,
            "httpx.Client(timeout=1)",
            "httpx.Client(timeout=None)",
            "timeout",
        ),
        (
            policy.test_handler_file_io,
            "@router.get('/')\ndef handle():\n    return status",
            "@router.get('/')\ndef handle():\n    return report.read_text()",
            "同期ファイル",
        ),
        (
            policy.test_route_environment,
            "key = settings().region",
            "key = os.getenv('REGION')",
            "設定関数",
        ),
        (
            policy.test_empty_exception_handlers,
            "try:\n    run()\nexcept ValueError:\n    raise",
            "try:\n    run()\nexcept ValueError:\n    pass",
            "再送出",
        ),
        (
            policy.test_broad_error_fallback,
            "def lookup():\n    try: return run()\n    except KeyError: return None",
            "def lookup():\n    try: return run()\n    except Exception: return None",
            "回復できる",
        ),
        (frontend.test_no_arbitrary_utilities, "'gap-small'", "'gap-[6px]'", "デザインシステム"),
        (frontend.test_feature_buttons, "btn('保存')", "t.button('保存')", "共通のボタン"),
        (
            policy.test_strict_boundary_types,
            "from typing import Final",
            "from typing import Any",
            "永続化",
        ),
        (
            policy.test_placeholder,
            "def run(): return 1",
            "def run(): raise NotImplementedError()",
            "未実装",
        ),
        (
            policy.test_test_doubles,
            "from datetime import date",
            "from unittest.mock import Mock",
            "テストダブル",
        ),
        (policy.test_deprecated_calls, "logging.warning('sample')", "logging.warn('sample')", "標準API"),
        (policy.test_named_python_functions, "def value(): return 1", "value = lambda: 1", "defで宣言"),
        (policy.test_runtime_file_size, "\n" * 849 + "value = 1", "\n" * 850 + "value = 1", "850行"),
        (
            policy.test_runtime_complexity,
            "def f(x):\n" + "    if x: return x\n" * 65,
            "def f(x):\n" + "    if x: return x\n" * 66,
            "分岐65",
        ),
    )
    for check, accepted, rejected, reason in edits:
        module = frontend if check.__module__ == frontend.__name__ else policy
        for snippet in (accepted, rejected):
            path = Path("example.py")
            monkeypatch.setattr(module, "modules", lambda *areas: {path: ast.parse(snippet)})
            if snippet == accepted:
                check()
            else:
                with pytest.raises(AssertionError, match=reason) as caught:
                    check()
                assert "example.py:" in str(caught.value)


@pytest.mark.parametrize(
    ("source", "allowed"),
    [
        pytest.param(
            "import unittest.mock as testing",
            False,
            id="absolute",
            marks=pytest.mark.case_detail("モックの絶対インポートを拒む。"),
        ),
        pytest.param(
            "from unittest.mock import Mock",
            False,
            id="member",
            marks=pytest.mark.case_detail("モック型のインポートを拒む。"),
        ),
        pytest.param(
            "from unittest import mock as testing",
            False,
            id="parent-member",
            marks=pytest.mark.case_detail("親モジュールからのモック参照も拒む。"),
        ),
        pytest.param(
            "from faker.providers import BaseProvider",
            False,
            id="generated-data",
            marks=pytest.mark.case_detail("ダミーデータ用ライブラリの下位モジュールも拒む。"),
        ),
        pytest.param(
            "import pytest_mock",
            False,
            id="pytest-mock",
            marks=pytest.mark.case_detail("pytest用モックのインポートを拒む。"),
        ),
        pytest.param(
            "from unittest import TestCase",
            True,
            id="other-unittest-member",
            marks=pytest.mark.case_detail("同じ親モジュールの別の要素は許可する。"),
        ),
        pytest.param(
            "import faker_helpers",
            True,
            id="shared-prefix",
            marks=pytest.mark.case_detail("対象名を接頭辞にもつ別パッケージは許可する。"),
        ),
        pytest.param(
            "from . import faker",
            True,
            id="relative",
            marks=pytest.mark.case_detail("同名のローカルモジュールを相対参照できる。"),
        ),
        pytest.param(
            "from app import faker",
            True,
            id="unrelated-member",
            marks=pytest.mark.case_detail("無関係なパッケージの同名の要素を許可する。"),
        ),
    ],
)
def test_mock_import_rule_checks_full_module_names(monkeypatch, source, allowed):
    """配布コードの静的インポートから対象のモックライブラリだけを識別する。"""
    from tests.architecture.core import test_development_policy as policy

    path = Path("example.py")
    monkeypatch.setattr(policy, "modules", lambda: {path: ast.parse(source)})
    message = ""
    try:
        policy.test_test_doubles()
    except AssertionError as error:
        message = str(error)
    if allowed:
        assert not message, "[test-double-imports-match-package] " + message
    else:
        assert "テストダブル" in message and "example.py:1" in message, (
            "[test-double-imports-match-package] " + message
        )


def test_lint_suppression_requires_explanation_text(tmp_path, monkeypatch):
    """ルール番号と説明は受理し、空の理由欄や別の制御コメントは拒否する。"""
    from tests.architecture.core import test_development_policy as policy

    file = tmp_path / "example.py"
    monkeypatch.setattr(policy, "project_files", lambda *args: (file,))
    directive = "from module import fixture  # noqa: F401"
    for source, allowed in (
        ("# pytestのフィクスチャとして参照する。\n" + directive, True),
        (directive + "  # pytestのフィクスチャとして参照する。", True),
        (directive + " 理由：pytestのフィクスチャとして参照する。", True),
        ("# lint抑止のキーワード noqa をここで説明する。\nvalue = 1", True),
        ("# 空欄の扱いを調べる。\nfrom module import fixture  # noqa", False),
        (directive, False),
        ("#\n" + directive, False),
        ("# fmt: skip\n" + directive, False),
        (directive + " 理由：", False),
    ):
        file.write_text(source + "\n", encoding="utf-8")
        try:
            policy.test_lint_suppression_reason()
        except AssertionError as error:
            assert "抑止するルール番号と理由" in str(error)
            actual = False
        else:
            actual = True
        assert actual == allowed, f"[lint-suppression-explains-reason] {source}"


def test_skip_issue_tracks_the_reason_argument(tmp_path, monkeypatch):
    """スキップ理由のIssue番号だけを受理し、条件や他の引数の番号を理由に数えない。"""
    from tests.architecture.core import test_development_policy as policy

    file = tmp_path / "test_example.py"
    monkeypatch.setattr(policy, "project_files", lambda *args: (file,))
    for source, accepted in (
        ('pytest.skip("環境が未対応 #271")', True),
        ('p.mark.skip(reason="未検証 #271")', True),
        ('pytest.mark.skipif(platform == "other", reason=f"環境待ち: {platform} #271")', True),
        ('pytest.mark.skipif("#271" in platform, reason="環境待ち")', False),
        ('pytest.mark.skipif("#271" in platform)', False),
        ('pytest.skip("環境待ち", allow_module_level=flag("#271"))', False),
        ('pytest.mark.skipif(True, reason="環境待ち", unrelated="#271")', False),
    ):
        file.write_text("import pytest as p\n" + source + "\n")
        try:
            policy.test_skip_issue()
        except AssertionError as error:
            assert "skip理由に追跡するIssue" in str(error)
            passed = False
        else:
            passed = True
        assert passed == accepted, f"[skip-issue-only-in-reason] {source}"
