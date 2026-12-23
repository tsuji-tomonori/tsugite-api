"""組織画面の登録パスから確定する操作と、利用者別の表示条件を解釈する。"""

import ast
from dataclasses import dataclass

from packages.frontend.src.web_app.routing.workspace_path import directory_page, split_location

TAIL = "{…}"
ADMIN = "管理者"
LEAD = "対象組織のリーダー"
MEMBER = "一般利用者"
ROLES = (ADMIN, LEAD, MEMBER)


@dataclass(frozen=True)
class WorkspacePath:
    root: str
    known: tuple[str, ...]
    open_tail: bool

    @classmethod
    def from_screen(cls, page):
        # 属性値ルートでは最初の可変要素が属性名になり、残りが操作になる。
        root, parts = split_location(page + (TAIL + "/" + TAIL if page.endswith("/") else ""))
        return cls(root, tuple(p for p in parts if p != TAIL), TAIL in parts)

    def condition(self, node):
        match node:
            case ast.Compare(
                left=ast.Call(func=ast.Name(id="directory_page"), args=[ast.Name(id="parts")]),
                ops=[ast.IsNot()],
                comparators=[ast.Constant(value=None)],
            ):
                if not self.open_tail:
                    return directory_page(list(self.known)) is not None
                if not self.known or self.known == ("page",):
                    return None
                return False
            case ast.Name(id="parts"):
                return True if self.known else None if self.open_tail else False
            case ast.Compare(left=ast.Name(id="parts"), ops=[ast.Eq()], comparators=[ast.List() as seq]):
                expected = [v.value for v in seq.elts if isinstance(v, ast.Constant)]
                if len(expected) == len(seq.elts):
                    if self.open_tail:
                        return False if tuple(expected[: len(self.known)]) != self.known else None
                    return tuple(expected) == self.known
        return None


def role_condition(scope, node, role):
    if not scope.startswith(("components.workspace", "actions.workspace.")):
        return None
    match node:
        case ast.Subscript(value=owner, slice=ast.Constant(value="admin")) if ast.unparse(owner) in (
            "data",
            "target.data",
        ):
            return role == ADMIN
        case ast.Compare(
            left=ast.Subscript(value=ast.Name(id="unit"), slice=ast.Constant(value="id")),
            ops=[ast.In()],
            comparators=[ast.Subscript(value=ast.Name(id="data"), slice=ast.Constant(value="leads"))],
        ):
            return role == LEAD
    return None
