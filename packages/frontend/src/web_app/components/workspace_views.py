"""部署とプロジェクトの一覧・編集部品を描画する。"""

from __future__ import annotations

from collections.abc import Iterator
from typing import Any
from urllib.parse import quote

from apis import client
from apis import organization as organization_api
from js import window
from puepy import t
from routing.portal_navigation import go
from runtime.portal_ui import action, ctx, route, value, viewer

from components.controls import btn, field, link
from components.list_layout import result_table
from components.pagination import pagination
from components.work_tabs import route_tabs
from components.workspace_lifecycle import LifecyclePreview

PAGE_SIZE = 10


def url(root: str, *parts: str | int) -> str:
    """組織内の操作URLを作る。"""
    return "/".join([root, *(quote(str(part), safe="") for part in parts)])


def endpoint(unit: dict[str, Any]) -> str:
    """組織に対応するAPIパスを作る。"""
    return "/workspace/units/" + quote(unit["id"], safe="")


def ancestors(unit: dict[str, Any] | None, by_id: dict[str, dict[str, Any]]) -> Iterator[dict[str, Any]]:
    """親組織を循環せずにたどる。"""
    seen = set()
    while unit and unit["id"] not in seen:
        seen.add(unit["id"])
        yield unit
        unit = by_id.get(unit.get("parent") or "")


def unit_paths(by_id: dict[str, dict[str, Any]]) -> dict[str, str]:
    """組織IDから階層名を引ける辞書を作る。"""
    return {
        key: " / ".join(reversed([u["name"] for u in ancestors(unit, by_id)]))
        for key, unit in by_id.items()
    }


def unit_state(unit: dict[str, Any], by_id: dict[str, dict[str, Any]]) -> str:
    """上位組織から継承する停止状態を表示名にする。"""
    for parent in ancestors(unit, by_id):
        if parent["stopped"]:
            return "利用停止中" if parent == unit else parent["name"] + "の設定により利用停止中"
    return "利用可能"


def directory_rows(
    root: str, kind: str, by_id: dict[str, dict[str, Any]], paths: dict[str, str]
) -> list[dict[str, Any]]:
    """同じ一覧と詳細の両方で、階層名と識別子を同じ順に並べる。"""
    return sorted(
        (u for u in by_id.values() if u["kind"] == kind),
        key=lambda u: (paths[u["id"]], u["id"]),
        reverse=ctx.get("directory_descending", {}).get(root, False),
    )


def directory_slice(rows: list[dict[str, Any]], number: int) -> tuple[int, int, list[dict[str, Any]]]:
    """描画と人数取得が同じページの組織だけを使うようにする。"""
    pages = max(1, (len(rows) + PAGE_SIZE - 1) // PAGE_SIZE)
    number = max(1, min(pages, number))
    start = (number - 1) * PAGE_SIZE
    return number, pages, rows[start : start + PAGE_SIZE]


def summary_cells(row: dict[str, Any]) -> None:
    """未確認と、確認できた0人やリーダーなしを分ける。"""
    count, leaders = row.get("member_count"), row.get("leaders")
    t.td(f"{count}人" if type(count) is int and count >= 0 else "未確認")
    with t.td():
        if not isinstance(leaders, list) or not all(isinstance(name, str) and name for name in leaders):
            t.span("未確認")
        elif not leaders:
            t.span("なし")
        else:
            with t.ul(classes="workspace-leaders"):
                for name in leaders:
                    t.li(name)


def directory_tabs(root: str, preview: LifecyclePreview | None = None) -> None:
    """閲覧できる組織の一覧と、選んだ組織の管理操作を並べる。"""
    route_tabs(
        "組織の表示",
        root,
        (("departments", "部署"), ("projects", "プロジェクト")),
        extra=preview.transfer_tab if preview else None,
    )


def list_view(
    root: str,
    label: str,
    kind: str,
    data: dict[str, Any],
    by_id: dict[str, dict[str, Any]],
    paths: dict[str, str],
    number: int,
) -> None:
    """組織一覧をページ単位で描画する。"""
    custom = root.startswith("attributes/")
    if not custom:
        directory_tabs(root)
    rows = directory_rows(root, kind, by_id, paths)
    descending = ctx.get("directory_descending", {}).get(root, False)

    async def change_order() -> None:
        ctx.setdefault("directory_descending", {})[root] = not descending
        await go(root)

    number, pages, displayed = directory_slice(rows, number)
    start = (number - 1) * PAGE_SIZE
    own = set(data["my_units"])
    description = {
        "departments": "部署名で所属を確認。親部署は一覧に表示されます。",
        "projects": "プロジェクト名で所属を確認できます。",
    }.get(root)
    if description:
        t.p(description, classes="directory-description")
    with t.div(classes="directory-toolbar"):
        t.strong(f"全 {len(rows)} 件")
        if data["admin"]:
            link("値を追加" if custom else label + "を作成", root + "/create", button=True)
    if not rows:
        t.p(label + "は登録されていません。")
        return
    columns: tuple[str, ...] = (
        ("名称", "識別子", "上位の値", "自分の所属")
        if custom
        else ("名称", "識別子", "親部署", "利用状態", "自分の所属")
    )
    snapshot: tuple[str, str | None, tuple[str, ...], dict[str, Any]] | tuple[()] = ctx.get(
        "workspace_summaries", ()
    )
    show_summary = not custom and data["admin"] and (ctx.get("me") or {}).get("admin") is True
    summaries = (
        snapshot[3]
        if show_summary
        and snapshot
        and snapshot[:3] == (route(), viewer(), tuple(row["id"] for row in displayed))
        else {}
    )
    if show_summary:
        columns += ("人数", "リーダー")
    show_product_count = root == "projects"
    from actions.dashboard_projects import can_filter_dashboard

    user = ctx.get("me") or {}
    show_usage = show_product_count and can_filter_dashboard(user)

    async def view_usage(project: str) -> None:
        if viewer() == user.get("subject") and project in data["my_units"]:
            ctx["dashboard_project_choice"] = (user["subject"], project)
            await go("dashboard")

    count_snapshot = ctx.get("workspace_product_counts")
    product_counts = (
        count_snapshot[2]
        if show_product_count and count_snapshot and count_snapshot[:2] == (route(), viewer())
        else {}
    )
    if show_product_count:
        columns += ("本人が利用できるAPI商品数",)
    if show_usage:
        columns += ("利用状況",)
    with result_table(label + "一覧", columns, sort_first=(descending, action(change_order))):
        for row in displayed:
            with t.tr():
                with t.th(scope="row"):
                    if root == "departments" and row.get("parent") in by_id:
                        t.small(paths[row["parent"]] + " ／ ", classes="muted")
                    link(row["name"], url(root, "detail", row["id"]), resume=True)
                t.td(row["id"], classes="mono")
                t.td(paths.get(row.get("parent") or "", "—"))
                if not custom:
                    t.td(unit_state(row, by_id))
                t.td(("リーダー" if row["id"] in data["leads"] else "所属") if row["id"] in own else "—")
                if show_summary:
                    summary_cells(summaries.get(row["id"], {}))
                if show_product_count:
                    count = product_counts.get(row["id"])
                    t.td(str(count) if count is not None else ("未確認" if row["id"] in own else "—"))
                if show_usage:
                    with t.td():
                        if (
                            row["id"] in own
                            and row["id"] in user["projects"]
                            and not any(unit["stopped"] for unit in ancestors(row, by_id))
                        ):
                            btn(row["name"] + "の利用状況", view_usage, row["id"], intent="view")
                        else:
                            t.span("—")
    pagination(
        label + "一覧のページ",
        number,
        pages,
        lambda n: go(url(root, "page", n)),
        href=lambda n: "#/" + url(root, "page", n),
        status=f"{start + 1}–{min(start + PAGE_SIZE, len(rows))} 件 / 全 {len(rows)} 件（{number} / {pages} ページ）",
    )


def unit_editor(
    root: str,
    kind: str,
    label: str,
    by_id: dict[str, dict[str, Any]],
    paths: dict[str, str],
    unit: dict[str, Any] | None = None,
) -> None:
    """組織の作成・編集フォームを描画する。"""
    draft = unit or {}
    custom = root.startswith("attributes/")

    async def save() -> None:
        key = draft["id"] if unit else value("org-unit-id")
        if not key or not value("org-unit-name"):
            raise client.InputError("名称と識別子を入力してください")
        if not unit and key in by_id:
            raise client.InputError("この識別子は既に使われています")
        try:
            await organization_api.save_unit(
                key,
                {
                    "name": value("org-unit-name"),
                    "kind": kind,
                    "parent": value("org-parent"),
                    **({"interest_access": value("org-interest")} if kind != "project" else {}),
                },
            )
        except client.ResponseError as error:
            if (
                not unit
                and (kind in {"department", "project"} or custom)
                and (error.status == 422 and str(error) == "識別子を確認してください")
            ):
                raise client.FieldError({"org-unit-id": str(error)}) from error
            raise
        await go(url(root, "detail", key))
        ctx["message"] = label + "を保存しました"

    cancel = url(root, "detail", unit["id"]) if unit else root
    if not unit or root in ("departments", "projects"):
        cancel = ctx.get("directory_origin", cancel)
    with t.section(classes="box"):
        field("名称", "org-unit-name", text=draft.get("name", ""))
        if not unit:
            field("識別子", "org-unit-id", placeholder="例　sales-west")
        if kind != "project":
            field(
                "商品利用状況を閲覧できる人",
                "org-interest",
                options=[
                    ("off", "管理者のみ"),
                    ("leaders", "管理者とこの所属のリーダー"),
                    ("members", "管理者とこの所属の全員"),
                ],
                text=draft.get("interest_access", "off"),
            )
        parents = [
            (k, paths[k])
            for k, row in by_id.items()
            if row["kind"] == (kind if custom else "department")
            and all(a["id"] != draft.get("id") for a in ancestors(row, by_id))
        ]
        field(
            "上位の値" if custom else "親部署",
            "org-parent",
            options=[("", "指定なし"), *sorted(parents, key=lambda p: p[1])],
            text=draft.get("parent") or "",
        )
        with t.div(classes="btn-grouping unit-form-actions"):
            btn("保存", save, intent="execute")
            link("キャンセル", cancel, button=True)


def destinations(
    unit: dict[str, Any], by_id: dict[str, dict[str, Any]], paths: dict[str, str]
) -> list[tuple[str, str]]:
    """移管元とその配下を除いた同種の組織を候補にする。"""
    key = unit["id"]
    return sorted(
        (other, paths[other])
        for other, row in by_id.items()
        if row["kind"] == unit["kind"] and key not in {u["id"] for u in ancestors(row, by_id)}
    )


def retirement_form(
    root: str,
    label: str,
    unit: dict[str, Any],
    by_id: dict[str, dict[str, Any]],
    paths: dict[str, str],
    preview: LifecyclePreview | None = None,
) -> None:
    """組織の移管と削除操作を表示する。"""
    key = unit["id"]
    candidates = list(preview.candidates.items()) if preview else destinations(unit, by_id, paths)
    selected_receipt = ctx.get("project_transfer_receipt")

    async def remove_confirmed() -> None:
        scope = (route(), viewer()) if root == "projects" else None
        await organization_api.delete_unit(endpoint(unit))
        if scope is not None and (route(), viewer()) != scope:
            return
        recipient = (
            selected_receipt[1]["destination"]
            if (scope is not None and selected_receipt and selected_receipt[0] == scope[1])
            else ""
        )
        next_page = (
            url(root, "detail", recipient)
            if (recipient in by_id and recipient != key and by_id[recipient]["kind"] == "project")
            else root
        )
        await go(next_page)
        if scope is None or (route(), viewer()) == (next_page, scope[1]):
            ctx["message"] = label + "を削除しました"

    async def remove() -> None:
        if window.confirm(f"{unit['name']}（{key}）を削除しますか？"):
            await remove_confirmed()

    async def transfer_project(destination: str) -> None:
        origin, subject = route(), viewer()
        result = await organization_api.transfer_unit(
            endpoint(unit), {"destination": destination, "receipt": True}
        )
        if (route(), viewer()) != (origin, subject):
            return
        data = result.get("receipt")
        if (
            isinstance(data, dict)
            and data.get("source") == key
            and data.get("destination") == destination
            and all(
                type(count := data.get(name)) is int and count >= 0
                for name in ("internal_members", "moved_products", "moved_approved_grants")
            )
        ):
            ctx["project_transfer_receipt"] = (subject, data)
        else:
            ctx.pop("project_transfer_receipt", None)
        await go(url(root, "detail", destination))
        ctx["message"] = label + "を移管しました"

    async def transfer() -> None:
        destination = value("unit-destination")
        if destination not in dict(candidates):
            raise client.InputError("移管先を選択してください")
        if window.confirm(f"{paths[key]} を {paths[destination]} へ移管し、移管元を廃止しますか？"):
            await organization_api.transfer_unit(endpoint(unit), {"destination": destination})
            await go(url(root, "detail", destination))
            ctx["message"] = label + "を移管しました"

    if (
        root == "projects"
        and preview
        and selected_receipt
        and selected_receipt[0] == viewer()
        and selected_receipt[1]["destination"] == key
    ):
        report = selected_receipt[1]
        with t.section(aria_label="確定した移管結果"):
            t.p(f"移管元：{report['source']} ／ 移管先：{key}")
            t.p(f"確定時の有効な直接所属（内部記録）：{report['internal_members']}人")
            t.p(f"提供元を移管したAPI商品：{report['moved_products']}件")
            t.p(f"移管した承認済み利用権：{report['moved_approved_grants']}件")
            t.p("外部の所属は未確認です。")
    with (
        t.section(
            id="unit-transfer",
            classes="box transfer-panel",
            aria_labelledby="unit-transfer-tab",
            hidden=not preview.expanded,
        )
        if preview
        else t.details(classes="box transfer-panel")
    ):
        if not preview:
            t.summary("移管・削除")
        if root.startswith("attributes/"):
            t.p("同じ項目の別の値に、所属者と下位の値を移管します。")
        else:
            t.h3("所属と設定を移管", classes="panel-heading", data_icon="transfer")
            with t.div(classes="transfer-origin"):
                t.span("移管元")
                t.strong(paths[key])
            t.p("移管すると、所属者・配下の組織・API商品・利用権・認証情報を移管先に引き継ぎます。")
            t.p(
                "移管先の所属者にも共有の利用権が適用されます。監査履歴には当時の識別子が残ります。",
                classes="muted",
            )
        field(
            "移管先",
            "unit-destination",
            options=[("", "選択してください"), *candidates],
            text=preview.destination if preview else "",
            on_change=preview.change if preview else None,
        )
        if preview:
            preview.controls()
        if root == "projects" and preview:
            preview.project_transfer(transfer_project)
        else:
            btn(label + "を移管", transfer, intent="danger")
        t.p("所属者や利用中の設定がない組織は削除できます。廃止した識別子は再使用できません。")
        if root == "projects" and preview:
            preview.project_removal(remove_confirmed)
        else:
            btn(label + "を削除", remove, intent="danger")
