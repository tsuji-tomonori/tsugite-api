"""集計の期間と対象を管理する。"""

from __future__ import annotations

from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from typing import Any, NamedTuple

from apis import activity as activity_api
from apis import organization as organization_api
from runtime.portal_ui import ctx


def time_params() -> dict[str, Any]:
    """絞り込み条件からUTCの集計期間を作る。"""
    f = ctx["filters"]
    end = datetime.now(UTC)
    start = end - timedelta(hours=int(f["hours"]))
    return {
        k: v
        for k, v in {
            "start": f["start"] or start.isoformat(),
            "end": f["end"] or end.isoformat(),
            "unit": f["unit"],
            "asset_id": f["asset"],
            "project": f["project"],
            "environment": f["env"],
            "status": f["status"],
        }.items()
        if v
    }


class LoadedDimensions(NamedTuple):
    """同じ参照で取得した、組織構成と集計対象の組。"""

    workspace: dict[str, Any]
    options: list[dict[str, Any]]


def dimension_unit(scope: str, workspace: dict[str, Any], unit: str) -> str:
    """取得した組織構成で、検索指定の所属を利用できるか確かめる。"""
    allowed = workspace["leads"]
    if scope == "audit" and ctx["me"].get("auditor"):
        allowed = [u["id"] for u in workspace["units"] if u["kind"] in ("department", "project")]
    return unit if scope != "personal" and unit in allowed else ""


async def query_dimensions(scope: str, unit: str) -> list[dict[str, Any]]:
    """指定された範囲と所属に限って候補を取得する。"""
    if scope == "metrics":
        return await activity_api.dimensions("/metric-dimensions", {"unit": unit})
    return await activity_api.dimensions("/access-logs/dimensions", {"unit": unit, "scope": scope})


async def load_dimensions(scope: str = "metrics") -> LoadedDimensions:
    """閲覧範囲に合わせて集計軸の候補を取得する。"""
    workspace = await organization_api.workspace()
    ctx["workspace"] = workspace
    unit = dimension_unit(scope, workspace, ctx["filters"]["unit"])
    ctx["filters"]["unit"] = unit
    options = await query_dimensions(scope, unit)
    ctx["dims"] = options
    return LoadedDimensions(workspace, options)


async def read_log_dimensions(
    scope: str, unit: str, current: Callable[[], bool]
) -> LoadedDimensions | None:
    """同じ詳細または復帰操作の間だけ、組織と候補を現在の検索条件へ書かずに揃える。"""
    try:
        workspace = await organization_api.workspace()
        if not current() or dimension_unit(scope, workspace, unit) != unit:
            return None
        options = await query_dimensions(scope, unit)
    except Exception:
        if current():
            raise
        return None
    return LoadedDimensions(workspace, options) if current() else None
