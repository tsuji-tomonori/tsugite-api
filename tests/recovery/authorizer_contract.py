"""切り戻し対象の正本テストから、既知の版別呼出し契約を選ぶ。"""

import ast
import sys
from pathlib import Path

CURRENT = 'authorizer.check_operation.assert_called_once_with(db, asset, actor, "GET /items", "project", environment="sandbox")'
LEGACY = 'authorizer.check_operation.assert_called_once_with(db, asset, actor, "GET /items", "project")'


def contract_call(source: str) -> ast.Call:
    """実行結果ではなく、その版が持つ正本の明示的な期待だけを参照する。"""
    functions = [
        node
        for node in ast.parse(source).body
        if isinstance(node, ast.FunctionDef) and node.name == "test_allow_operation"
    ]
    if len(functions) != 1:
        raise ValueError("許可操作の版別契約テストが一意ではありません")
    calls = [
        node
        for node in ast.walk(functions[0])
        if isinstance(node, ast.Call)
        and ast.unparse(node.func) == "authorizer.check_operation.assert_called_once_with"
    ]
    if len(calls) != 1:
        raise ValueError("許可操作の版別呼出し契約が一意ではありません")
    return calls[0]


def contract_shape(call: ast.AST) -> str:
    """明示されていない旧版形式は拒否する。"""
    return ast.dump(call, include_attributes=False)


def adapt(current: str, historical: str) -> str:
    """現行テストの検査内容は保ち、既知の旧版の呼出し契約だけを置換する。"""
    call = contract_call(current)
    modern = ast.parse(CURRENT, mode="eval").body
    legacy = ast.parse(LEGACY, mode="eval").body
    if contract_shape(call) != contract_shape(modern):
        raise ValueError("現行の環境指定契約が変更されています")
    old = contract_shape(contract_call(historical))
    if old == contract_shape(modern):
        return current
    if old != contract_shape(legacy):
        raise ValueError("切り戻し先の未知の呼出し契約です")
    if call.end_lineno is None or call.end_col_offset is None:
        raise ValueError("置換する契約の範囲を特定できません")
    lines = current.splitlines(keepends=True)
    first = call.lineno - 1
    last = call.end_lineno - 1
    # 変更対象の関数はASCIIの呼び出し期待のみ。残りの現行テストは保持する。
    return (
        "".join(lines[:first])
        + lines[first][: call.col_offset]
        + LEGACY
        + lines[last][call.end_col_offset :]
        + "".join(lines[last + 1 :])
    )


if __name__ == "__main__":
    path = Path(sys.argv[1])
    path.write_text(adapt(path.read_text(), sys.stdin.read()), encoding="utf-8")
