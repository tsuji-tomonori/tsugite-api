"""反例の前提と最初の違反を保って操作列を短くし、同じ入力から一つのpytestを生成する。"""

from hashlib import sha256
from pathlib import Path

from packages.tools.design.obligation_trace import HANDOFF
from packages.tools.testing.mutation_test import detected, run_test
from tests.support.business_examples import reference


def shrink(operations, reproduces):
    """一度に一操作ずつ削除し、有効な部分列で同じ違反を再現できなくなるまで繰り返す。"""
    if not operations or not reproduces(operations):
        raise ValueError("実装で再現しない反例")
    while True:
        for index in range(len(operations)):
            shorter = operations[:index] + operations[index + 1 :]
            if shorter and reproduces(shorter):
                operations = shorter
                break
        else:
            return operations


def generate(operations):
    examples = reference(operations)
    if operations[-1] != "revokeBeforeForward":
        raise ValueError("取消が最初の不一致になる操作列が必要です")
    source = f'''"""受信中に別の取引で利用権を取り消す回帰例を再生する。"""

from tests.support.business_examples import Outcome
from tests.support.decision_replay import grants


def test_committed_revocation(portal, monkeypatch):
    """申請前の利用権なしから承認し、本文受信中の取消確定後は転送しない。"""
    claim = "{HANDOFF.identifier}"
    perform = grants(portal, monkeypatch)
    for operation, expected in {tuple(zip(operations, examples, strict=True))!r}:
        observed = perform(operation)
        assert observed.http == expected.http, f"[generated-revocation] {{claim}} {{operation}}"
        assert observed.stored == expected.stored and observed.changed == expected.changed
        assert observed.forwarded == expected.forwarded
'''
    return f"test_generated_{sha256(source.encode()).hexdigest()[:16]}.py", source


def regression(workspace: Path, divergence, mutation):
    """各候補を正常版と単独で最終確認を省いた版の両方に通す。"""
    operations = tuple(record["操作"] for record in divergence)
    if not operations or divergence[-1]["主張"] != HANDOFF.identifier:
        raise ValueError("未確定の仕様または対象外の反例")
    path = workspace / mutation.source
    original = path.read_text()
    if original.count(mutation.before) != 1:
        raise ValueError("変異位置が一意ではありません")
    variants = {}

    def reproduces(candidate):
        if candidate in variants:
            return variants[candidate]
        try:
            filename, source = generate(candidate)
        except ValueError:
            return False
        target = Path("packages/backend/tests") / filename
        (workspace / target).write_text(source)
        node = str(target) + "::test_committed_revocation"
        normal, cases = run_test(workspace, node)
        if (
            normal.returncode
            or len(cases) != 1
            or any(cases[0].find(s) is not None for s in ("failure", "error", "skipped"))
        ):
            raise ValueError(f"正常版で回帰試験が失敗 {node}")
        try:
            path.write_text(original.replace(mutation.before, mutation.after))
            broken, cases = run_test(workspace, node)
        finally:
            path.write_text(original)
        found = detected(broken.returncode, cases, node, "generated-revocation")
        variants[candidate] = found and "revokeBeforeForward" in cases[0].find("failure").get("message")
        return variants[candidate]

    # 対照の有効な転送を挟んだ反例も実際に再生し、違反に不要なら削除する。
    full = (*operations[:-1], "invoke", operations[-1])
    minimal = shrink(full, reproduces)
    name, source = generate(minimal)
    if not reproduces(operations):
        raise ValueError("元の反例が主張の検査式で再現しません")
    return {
        "区分": "意図的な欠陥の検出",
        "主張": HANDOFF.identifier,
        "元の操作": operations,
        "対照を含む入力": full,
        "最短化後": minimal,
        "正常版": "成功",
        "欠陥版": "generated-revocation",
        "ファイル": name,
        "pytest": source,
    }
