"""組織画面のURLから対象と操作を取り出す。"""

from urllib.parse import unquote


def split_location(path: str) -> tuple[str, list[str]]:
    """属性名と旧URLの別名を解決し、操作パスを復号する。"""
    root, *parts = path.split("/")
    if root == "attributes" and parts:
        return "attributes/" + parts[0], [unquote(part) for part in parts[1:]]
    return ("departments" if root == "workspace" else root), [unquote(part) for part in parts]


def directory_page(parts: list[str]) -> int | None:
    """一覧の先頭と有効なページ番号を詳細の操作パスから区別する。"""
    if not parts:
        return 1
    if len(parts) == 2 and parts[0] == "page":
        number = parts[1]
        if number.isascii() and number.isdecimal() and len(number) < 10:
            return int(number)
    return None
