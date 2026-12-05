"""権限一覧と画面仕様書で使う画面の役割とリンク先を定める。"""


def screen_anchor(path):
    return f"screen-{path}"


def screen_role(path, purpose, description):
    role = purpose or description
    if not isinstance(role, str) or not role.strip() or len(role.splitlines()) != 1:
        raise ValueError(f"画面の役割を1行で定義してください: {path}")
    return role
