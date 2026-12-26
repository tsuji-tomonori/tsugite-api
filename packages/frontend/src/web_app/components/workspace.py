"""部署とプロジェクトの表示を組み立てる。"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from actions.workspace import KINDS, kind_label, location, set_usage_state, toggle
from content.button_style import button_classes
from js import document
from puepy import t
from routing.portal_navigation import load
from routing.workspace_path import directory_page
from runtime.portal_ui import action, ctx, route, viewer

from components import credential_views
from components import workspace_views as directory
from components.controls import btn, field, link
from components.department_trend import scope_hierarchy, trend_chart
from components.page_heading import page_heading
from components.stop_reason import stop_reason_field, stop_reason_reference
from components.workspace_lifecycle import LifecyclePreview
from components.workspace_members import affiliation_editor, members_view
from components.workspace_monitor import monitoring_view


def page_title() -> str:
    """組織の種類と操作から見出しを作る。"""
    root, parts = location()
    label = kind_label(root)[1]
    suffix = {
        "create": "の作成",
        "edit": "の編集",
        "detail": "の詳細",
        "monitor": "のモニタリング",
        "member": "の所属設定",
    }
    if root.startswith("attributes/"):
        label += "の値"
    return label + suffix.get(parts[0] if parts else "", "一覧")


def project_stop_dialog(unit: dict[str, Any]) -> None:
    """停止の対象と限定保存する理由を、確定前に同じ画面内で確認する。"""
    dialog_id = "project-stop-dialog"

    def open_dialog(_event: Any) -> None:
        if not ctx["busy"]:
            document.getElementById(dialog_id).showModal()
            document.getElementById("stop-reason").focus()

    def cancel(event: Any) -> None:
        if not ctx["busy"]:
            document.getElementById(dialog_id).close()
        event.preventDefault()

    def submit(event: Any) -> None:
        event.preventDefault()
        if not ctx["busy"]:
            action(set_usage_state, unit, True)(event)

    t.button(
        "利用を停止",
        type="button",
        classes=button_classes("danger"),
        on_click=open_dialog,
    )
    with t.dialog(
        id=dialog_id,
        classes="managed-grants-dialog",
        aria_labelledby="project-stop-title",
        on_cancel=cancel,
    ):
        t.h3("プロジェクトの利用を停止", id="project-stop-title")
        t.p("対象：" + unit["name"])
        t.p("別の部署・プロジェクトの設定は変更しません。")
        with t.form(on_submit=submit):
            stop_reason_field()
            with t.div(classes="actions"):
                t.button("キャンセル", type="button", on_click=cancel, classes=button_classes("view"))
                t.button("停止する", type="submit", classes=button_classes("danger"))


def usage_settings(unit: dict[str, Any], state: dict[str, Any]) -> None:
    """利用停止と有効期限の編集操作を表示する。"""
    with t.section(classes="box", aria_label="利用設定"):
        t.h3("利用設定")
        if unit["kind"] == "department":
            t.p("対象：この部署と配下に所属する利用者、および配下のプロジェクトのAPI呼び出し")
            t.p("部署の所属により、兼務先での呼び出しにも影響することがあります。")
        else:
            t.p("対象：このプロジェクトのAPI呼び出し")
        t.p("対象内の定期処理にも影響します。別の部署・プロジェクトの設定は変更しません。")
        project_stop = unit["kind"] == "project" and not unit["stopped"]
        if not unit["stopped"] and not project_stop:
            stop_reason_field()
        stop_reason_reference("unit", unit["id"])
        with t.div(classes="btn-grouping"):
            if project_stop:
                project_stop_dialog(unit)
            else:
                btn(
                    "利用を再開" if unit["stopped"] else "利用を停止",
                    toggle,
                    unit,
                    intent="danger" if not unit["stopped"] else "execute",
                )
            credential_views.limit_view(state, field, btn, load, kind="units", identifier=unit["id"])


@dataclass(frozen=True)
class UnitView:
    """組織の詳細と操作欄が共有する表示対象。"""

    root: str
    parts: list[str]
    unit: dict[str, Any]
    data: dict[str, Any]
    by_id: dict[str, dict[str, Any]]
    paths: dict[str, str]
    managed: bool


def monitor_link(root: str, identifier: str) -> None:
    """対象のモニタリングを開くリンクを表示する。"""
    link("モニタリング", directory.url(root, "monitor", identifier), button=True)


def unit_heading(target: UnitView) -> None:
    """選択した組織の階層名と識別子を表示する。"""
    with t.div(classes="resource-heading"):
        t.h2(target.paths[target.unit["id"]])
        t.span(target.unit["id"], classes="mono")


def detail_panel(target: UnitView, preview: LifecyclePreview | None) -> None:
    """所属メンバーと管理者向けの操作を表示する。"""
    root, unit = target.root, target.unit
    with t.div(classes="unit-heading"):
        unit_heading(target)
        if root in KINDS:
            t.span(directory.unit_state(unit, target.by_id), classes="status-chip")
        if target.data["admin"] or target.managed:
            with t.div(classes="btn-grouping"):
                if target.data["admin"]:
                    link(
                        kind_label(root)[1] + "を編集",
                        directory.url(root, "edit", unit["id"]),
                        button=True,
                    )
                if target.managed:
                    monitor_link(root, unit["id"])
    if target.data["admin"]:
        directory.retirement_form(root, kind_label(root)[1], unit, target.by_id, target.paths, preview)
    members_view(root, unit, target.data)
    if target.managed:
        usage_settings(unit, ctx)


def unit_detail(target: UnitView, kind: str, label: str) -> None:
    """選んだ組織の一覧と、閲覧権限に応じた操作を同じ画面にまとめる。"""
    root, unit, paths = target.root, target.unit, target.paths
    preview = None
    if target.managed and target.data["admin"] and (ctx.get("me") or {}).get("admin") is True:
        preview = LifecyclePreview(unit["id"], paths, directory.destinations(unit, target.by_id, paths))
    if root in KINDS:
        directory.directory_tabs(root, preview)
    if not (ctx.get("directory_origin") or preview):
        detail_panel(target, preview)
        return
    with t.div(classes="paired-layout unit-pair"):
        rows = directory.directory_rows(root, kind, target.by_id, paths)
        start = rows.index(unit) // directory.PAGE_SIZE * directory.PAGE_SIZE
        with t.nav(classes="paired-list box", aria_label=label + "一覧"):
            with t.div(classes="unit-list-title"):
                t.strong(label)
                t.span(f"{len(rows)} 件")
            for row in rows[start : start + directory.PAGE_SIZE]:
                key = row["id"]
                with t.a(
                    data_icon="team",
                    href="#/" + directory.url(root, "detail", key),
                    aria_current="page" if key == unit["id"] else "false",
                ):
                    t.span(paths[key])
        with t.div():
            detail_panel(target, preview)


def edit_panel(target: UnitView) -> None:
    """管理者に組織名と親部署の編集欄を表示する。"""
    if len(target.parts) == 2 and target.data["admin"]:
        kind, label = kind_label(target.root)
        directory.unit_editor(target.root, kind, label, target.by_id, target.paths, target.unit)
    else:
        unavailable()


def monitor_panel(target: UnitView) -> None:
    """組織を管理できる利用者に集計を表示する。"""
    if len(target.parts) == 2 and target.managed:
        if route().startswith("departments/monitor/") and not target.data["admin"]:
            identifier, subject = target.unit["id"], viewer()
            usage = ctx.get("workspace_usage")
            rows = usage.get("members") if usage and usage.get("unit_id") == identifier else None
            members = rows if isinstance(rows, list) else None
            snapshot = ctx.get("workspace_department_trend")
            trend = snapshot[3] if snapshot and snapshot[:3] == (route(), subject, identifier) else None
            with t.div(classes="department-scope-monitor"):
                scope_hierarchy(target.unit, target.by_id, target.data["leads"], members, subject)
                trend_chart(trend)
        monitoring_view(target.unit, target.paths)
    else:
        unavailable()


def affiliation_panel(target: UnitView) -> None:
    """管理者に対象者の所属編集欄を表示する。"""
    if len(target.parts) in (2, 3) and target.data["admin"]:
        subject = target.parts[2] if len(target.parts) == 3 else None
        affiliation_editor(target.root, target.unit, target.data, subject)
    else:
        unavailable()


def unavailable() -> None:
    """表示できない組織操作の案内を描画する。"""
    t.p("この画面は利用できません。")


def view(draw: Callable[[UnitView], None] | None = None) -> None:
    """組織の一覧・詳細・編集・集計を組み立てる。"""
    root, parts = location()
    kind, label = kind_label(root)
    data = ctx.get("workspace")
    if data is None:
        t.p("一覧を取得できませんでした。")
        btn("再読み込み", load, intent="view")
        return
    if not label:
        t.p("メタデータ項目が見つかりません。")
        return
    by_id = {u["id"]: u for u in data["units"]}
    paths = directory.unit_paths(by_id)
    number = directory_page(parts)
    if not parts or number is not None:
        directory.list_view(root, label, kind, data, by_id, paths, number or 1)
        return
    if parts == ["create"] and data["admin"]:
        directory.unit_editor(root, kind, label, by_id, paths)
        return
    unit = by_id.get(parts[1]) if len(parts) >= 2 else None
    if not unit or unit["kind"] != kind:
        t.p("対象が見つかりません。")
        return
    managed = root in KINDS and (data["admin"] or unit["id"] in data["leads"])
    target = UnitView(root, parts, unit, data, by_id, paths, managed)
    if parts[0] == "detail" and len(parts) == 2:
        unit_detail(target, kind, label)
        return
    unit_heading(target)
    link("詳細に戻る", directory.url(root, "detail", unit["id"]))
    # 旧URLやパーセント符号化された操作名でも同じ権限検査を通す。
    panel = draw or {"edit": edit_panel, "monitor": monitor_panel, "member": affiliation_panel}.get(
        parts[0]
    )
    if panel:
        panel(target)
    else:
        unavailable()


def list_heading(root: str) -> None:
    """組織一覧に見出しを付ける。"""
    page_heading(kind_label(root)[1] + "一覧")
    view()
