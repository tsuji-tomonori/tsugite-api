"""部署とプロジェクトの画面状態を扱う。"""

from __future__ import annotations

import asyncio
from datetime import UTC, datetime
from typing import Any

from apis import activity as activity_api
from apis import client
from apis import organization as organization_api
from components import workspace_views as directory
from js import window
from routing.portal_navigation import load
from routing.workspace_path import directory_page, split_location
from runtime.portal_ui import ctx, route, viewer

from actions.department_trend import period, read_trend
from actions.stop_reason import entered_stop_reason

KINDS = {"departments": ("department", "部署"), "projects": ("project", "プロジェクト")}


def location() -> tuple[str, list[str]]:
    """現在のURLから対象の種類と操作を取り出す。"""
    return split_location(route())


def kind_label(root: str) -> tuple[str, str]:
    """登録済みの項目から種類と表示名を解決する。"""
    if root in KINDS:
        return KINDS[root]
    key = root.partition("/")[2]
    fields = (ctx.get("workspace") or {}).get("metadata_fields", [])
    return key, next((f["label"] for f in fields if f["key"] == key and not f["builtin"]), "")


def attribute_menu(user: dict[str, Any]) -> list[tuple[str, str]]:
    """任意項目に対応するメニューを作る。"""
    return [
        ("attributes/" + f["key"], f["label"])
        for f in user.get("metadata_fields", [])
        if not f["builtin"]
    ]


async def _product_count(key: str) -> tuple[str, int | None]:
    try:
        result = await activity_api.active_access_right_count(key)
    except client.ResponseError as exc:
        if exc.status == 401:
            raise
        return key, None
    count = result.get("active_product_count") if isinstance(result, dict) else None
    return key, count if type(count) is int and count >= 0 else None


async def load_workspace(page: str) -> None:
    """閲覧できる組織情報と集計を読み込む。"""
    request, subject = object(), viewer()
    ctx["workspace_request"] = request

    def current() -> bool:
        return page == route() and viewer() == subject and ctx.get("workspace_request") is request

    for key in (
        "workspace",
        "workspace_usage",
        "workspace_department_trend",
        "workspace_summaries",
        "workspace_product_counts",
        "workspace_lifecycle",
        "member_form",
    ):
        ctx.pop(key, None)
    data = await organization_api.workspace()
    if not current():
        return
    ctx["workspace"] = data
    root, parts = location()
    if root == "projects" and (not parts or directory_page(parts) is not None):
        by_id = {unit["id"]: unit for unit in data["units"]}
        rows = directory.directory_rows(root, "project", by_id, directory.unit_paths(by_id))
        _, _, shown = directory.directory_slice(rows, directory_page(parts) or 1)
        eligible = set(data["my_units"]) & set((ctx.get("me") or {}).get("projects", ()))
        keys = tuple(row["id"] for row in shown if row["id"] in eligible)
        counts = dict(await asyncio.gather(*(_product_count(key) for key in keys)))
        if not current():
            return
        ctx["workspace_product_counts"] = (page, subject, counts)
    if (
        root in KINDS
        and data["admin"]
        and (ctx.get("me") or {}).get("admin") is True
        and (not parts or (parts[0] == "page" and directory_page(parts) is not None))
    ):
        by_id = {unit["id"]: unit for unit in data["units"]}
        rows = directory.directory_rows(root, KINDS[root][0], by_id, directory.unit_paths(by_id))
        _, _, displayed = directory.directory_slice(rows, directory_page(parts) or 1)
        summary_keys = [unit["id"] for unit in displayed]
        if not summary_keys:
            return
        try:
            response = await organization_api.unit_summaries(summary_keys)
        except client.ResponseError as exc:
            if current() and exc.status == 401:
                raise
            return
        if (
            current()
            and (ctx.get("me") or {}).get("admin") is True
            and isinstance(response, dict)
            and isinstance(response.get("units"), list)
        ):
            matches = {
                row["unit_id"]: row
                for row in response["units"]
                if isinstance(row, dict)
                and isinstance(row.get("unit_id"), str)
                and row["unit_id"] in summary_keys
            }
            ctx["workspace_summaries"] = (page, subject, tuple(summary_keys), matches)
    if root in KINDS and len(parts) == 2 and parts[0] == "monitor":
        unit = next(
            (u for u in data["units"] if u["id"] == parts[1] and u["kind"] == KINDS[root][0]), None
        )
        if unit and (data["admin"] or unit["id"] in data["leads"]):
            usage = await organization_api.unit_usage(directory.endpoint(unit))
            if not current():
                return
            ctx["workspace_usage"] = usage
            if page.startswith("departments/monitor/") and not data["admin"]:
                start, end = period(datetime.now(UTC))
                try:
                    result = await activity_api.metrics(
                        {
                            "unit": unit["id"],
                            "start": start.isoformat(),
                            "end": end.isoformat(),
                            "minutes": 60,
                        }
                    )
                except client.ResponseError as exc:
                    if current() and exc.status == 401:
                        raise
                    return
                if current():
                    ctx["workspace_department_trend"] = (
                        page,
                        subject,
                        unit["id"],
                        read_trend(result, start, end),
                    )


async def set_usage_state(unit: dict[str, Any], stopped: bool) -> None:
    """選択した組織の状態を既存のAPIで変更する。"""
    verb = "停止" if stopped else "再開"
    data: dict[str, Any] = {"stopped": stopped}
    if stopped:
        data["stop_reason"] = entered_stop_reason()
    await organization_api.unit_state(directory.endpoint(unit), data)
    ctx.pop("stop_reason_result", None)
    await load()
    ctx["message"] = "API利用を" + verb + "しました"


async def toggle(unit: dict[str, Any]) -> None:
    """部署の停止と、組織の再開を従来の方法で確認する。"""
    stopped = not unit["stopped"]
    verb = "停止" if stopped else "再開"
    if stopped:
        entered_stop_reason()
    if window.confirm(unit["name"] + " のAPI利用を" + verb + "しますか？"):
        await set_usage_state(unit, stopped)
    else:
        ctx["keep_form"] = True
