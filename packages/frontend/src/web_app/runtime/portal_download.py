"""ブラウザーで生成したファイルを保存する。"""

from __future__ import annotations

from typing import Any, NamedTuple

from js import document, window


def save_blob(blob: Any, filename: str) -> None:
    """Blobを指定した名前でダウンロードする。"""
    url = window.URL.createObjectURL(blob)
    a = document.createElement("a")
    a.href = url
    a.download = filename
    document.body.appendChild(a)
    a.click()
    a.remove()
    window.URL.revokeObjectURL(url)


class DownloadNotice(NamedTuple):
    """実際に渡したファイルと、表示できる閲覧条件を保持する。"""

    selection: tuple[object, ...]
    filename: str
    row_count: int


def audit_reader(me: dict[str, Any]) -> tuple[object, ...]:
    """現在の利用者と監査に関わる範囲だけを、結果表示の照合に使う。"""
    return (
        me.get("subject"),
        bool(me.get("admin")),
        bool(me.get("auditor")),
        *(tuple(sorted(me.get(role, ()))) for role in ("leads", "owners", "projects")),
    )


def download_notice(notice: DownloadNotice | None, selection: tuple[object, ...]) -> str:
    """同じ閲覧条件のダウンロード開始だけを案内する。"""
    if notice is None or notice.selection != selection:
        return ""
    return f"{notice.filename}（{notice.row_count} 件）のダウンロードを開始しました。"
