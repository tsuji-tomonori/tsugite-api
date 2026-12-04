"""呼び出し元で真偽が確定した引数を使い、到達し得る文と例外ガードを識別する。"""

import ast
from functools import cache


def truth(expr, known):
    if isinstance(expr, ast.Constant):
        return bool(expr.value)
    if isinstance(expr, ast.Name):
        return known.get(expr.id)
    if isinstance(expr, ast.UnaryOp) and isinstance(expr.op, ast.Not):
        value = truth(expr.operand, known)
        return None if value is None else not value
    return None


def arguments(function, args, keywords):
    positional = [p.arg for p in (*function.args.posonlyargs, *function.args.args)]
    return [*zip(positional, args), *((kw.arg, kw.value) for kw in keywords if kw.arg)]


def known_arguments(function, args, keywords, known):
    return tuple(
        sorted(
            (param, value)
            for param, expr in arguments(function, args, keywords)
            if (value := truth(expr, known)) is not None
        )
    )


@cache
def rebound(node):
    return {
        item.id
        for item in ast.walk(node)
        if isinstance(item, ast.Name) and isinstance(item.ctx, (ast.Store, ast.Del))
    }


def reachable_nodes(index, func, bindings):
    function = index.functions[func]
    known = {key: value for key, value in bindings if key not in rebound(function)}

    def raises(scope, statement, values, seen):
        if isinstance(statement, ast.Raise):
            return True
        if isinstance(statement, ast.If):
            condition = truth(statement.test, values)
            if condition is None:
                return False
            branch = statement.body if condition else statement.orelse
            return len(branch) == 1 and raises(scope, branch[0], values, seen)
        if isinstance(statement, ast.Expr) and isinstance(call := statement.value, ast.Call):
            callee = index.resolve(scope, call.func)
            target = index.functions.get(callee)
            if (
                isinstance(target, ast.FunctionDef)
                and not target.decorator_list
                and callee not in seen
                and len(target.body) == 1
            ):
                args = dict(known_arguments(target, call.args, call.keywords, values))
                return raises(callee, target.body[0], args, seen | {callee})
        return False

    def block(statements):
        for statement in statements:
            if (yield from visit(statement)):
                return True
        return False

    def visit(node):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            return False
        yield node
        if isinstance(node, ast.If):
            yield from visit(node.test)
            condition = truth(node.test, known)
            if condition is not None:
                return (yield from block(node.body if condition else node.orelse))
            body_stops = yield from block(node.body)
            else_stops = yield from block(node.orelse)
            return body_stops and else_stops
        for _, child in ast.iter_fields(node):
            if isinstance(child, list):
                yield from block(item for item in child if isinstance(item, ast.AST))
            elif isinstance(child, ast.AST):
                yield from visit(child)
        return isinstance(node, (ast.Return, ast.Raise, ast.Break, ast.Continue)) or (
            bool(known) and isinstance(node, ast.Expr) and raises(func, node, known, {func})
        )

    return known, block(function.body)
