"""手動送信の入力値と、例外で拒否される同一オリジンの範囲を識別する。"""

import ast

USER_URL = "<利用者指定URL>"
GUARDED = "<キー選択時>"
ORIGIN = "<同一オリジン>"


def required_prefix(function, values):
    """直列の検査でURLの先頭が一致しなければ必ず例外になる場合だけ範囲を返す。"""
    url = function.args.args[0].arg
    for stmt in function.body:
        if (
            isinstance(stmt, ast.Assign)
            and len(stmt.targets) == 1
            and isinstance(stmt.targets[0], ast.Name)
        ):
            if stmt.targets[0].id == url:
                return None
            values[stmt.targets[0].id] = expression(stmt.value, values)
        elif isinstance(stmt, ast.If) and stmt.body and isinstance(stmt.body[0], ast.Raise):
            terms = (
                stmt.test.values
                if isinstance(stmt.test, ast.BoolOp) and isinstance(stmt.test.op, ast.Or)
                else [stmt.test]
            )
            for term in terms:
                match term:
                    case ast.UnaryOp(
                        op=ast.Not(),
                        operand=ast.Call(
                            func=ast.Attribute(value=ast.Name(id=var), attr="startswith"), args=[arg]
                        ),
                    ) if var == url:
                        prefix = expression(arg, values)
                        if prefix and prefix.startswith(ORIGIN + "/"):
                            return prefix.removeprefix(ORIGIN)
        elif not isinstance(stmt, ast.Expr) or not isinstance(stmt.value, ast.Constant):
            break
    return None


def expression(node, values):
    match node:
        case ast.Constant(value=str() as value):
            return value
        case ast.BinOp(left=a, op=ast.Add(), right=b):
            left, right = expression(a, values), expression(b, values)
            return left + right if left is not None and right is not None else None
    return values.get(ast.unparse(node))
