"""利用申請の対象ごとに承認待ち・利用中の状態を照合する。"""

from collections.abc import Iterable
from typing import Any


def active_applications(
    asset: dict[str, Any], rights: Iterable[dict[str, Any]], subject: str
) -> dict[tuple[str, bool, str], str]:
    """商品・プロジェクト・申請対象・環境が一致する有効な申請を索引化する。"""
    return {
        (row["project"], bool(row.get("subject")), row["environment"]): row["status"]
        for row in rights
        if row["asset_id"] == asset["id"]
        and row["environment"] in asset["environments"]
        and row.get("subject") in (None, "", subject)
        and row["status"] in ("pending", "approved")
    }


def application_targets(asset: dict[str, Any], me: dict[str, Any]) -> Iterable[tuple[str, bool, str]]:
    """現在の所属で申請できる対象の組み合わせを列挙する。"""
    for project in dict.fromkeys([*me["projects"], me["personal_project"]]):
        for personal in (True,) if project == me["personal_project"] else (False, True):
            for env in asset["environments"]:
                yield project, personal, env
