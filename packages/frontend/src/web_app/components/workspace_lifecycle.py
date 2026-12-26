"""組織の移管と廃止を確定せず、選択中の対象の影響を表示する。"""

from __future__ import annotations

import asyncio
from collections.abc import Awaitable, Callable
from typing import Any

from apis import client
from apis import organization as organization_api
from content.button_style import button_classes
from js import document
from puepy import t
from runtime.portal_ui import ctx, route, run, value, viewer

from components.controls import btn

IMPACTS = (
    ("memberships", ""),
    ("child_units", "直下の組織"),
    ("products", "API商品"),
    ("review_routes", "承認経路"),
    ("pending_requests", "承認待ちの申請"),
    ("approved_grants", "承認済みの利用権"),
    ("credentials", "未失効の認証情報"),
    ("connection_settings", "接続設定がある組織"),
    ("monitoring_rules", "監視設定"),
    ("credential_limits", "組織のトークン上限設定"),
)


def member_count(count: Any) -> str:
    """不明な現在人数と、正規の0人を区別する。"""
    return f"{count}人" if type(count) is int and count >= 0 else "未確認"


def valid_impacts(data: Any) -> bool:
    """取得不足を件数ゼロで埋めず、完全な集計だけを描画する。"""
    return isinstance(data, dict) and all(
        type(count := data.get(key)) is int and count >= 0 for key, _ in IMPACTS
    )


def impact_details(result: dict[str, Any], *, transfer: bool, compact: bool = False) -> None:
    """既存の事前確認で取得できた内訳と確認時点の阻害理由だけを表示する。"""
    if (impacts := result["impacts"]) is None:
        t.p("影響件数：未確認")
    else:
        with t.dl(classes="managed-grants-fields" if compact else "transfer-counts"):
            for key, label in IMPACTS:
                if key == "memberships":
                    label = (
                        "移管対象の所属記録（無効を含む）"
                        if transfer
                        else "削除を妨げる直接所属者（内部記録による既存判定）"
                    )
                t.dt(label)
                t.dd(f"{impacts[key]}件")
    if result["blockers"]:
        t.p("現時点では" + ("移管" if transfer else "削除") + "できません。")
        with t.ul():
            for reason in result["blockers"]:
                t.li(reason)
    else:
        t.p("確認時点で阻害理由はありません。")


class LifecyclePreview:
    """元画面、閲覧主体、組織と移管先が一致する事前確認のみを描画する。"""

    def __init__(
        self,
        key: str,
        paths: dict[str, str],
        candidates: list[tuple[str, str]],
    ) -> None:
        self.key, self.paths, self.candidates = key, paths, dict(candidates)
        self.context = (route(), viewer(), key)
        self.workspace = ctx.get("workspace")
        self.state: dict[str, Any] = ctx.get("workspace_lifecycle", {})
        if self.state.get("context") != self.context:
            self.state = {"context": self.context, "selection": ""}

    @property
    def open(self) -> bool:
        """読み取り結果またはエラーを展開中かを返す。"""
        return "result" in self.state

    @property
    def expanded(self) -> bool:
        """事前確認の後、結果を閉じても操作欄を保つ。"""
        return self.state.get("expanded") is True

    @property
    def destination(self) -> str:
        """現在選んでいる移管先を返す。"""
        selected = self.state.get("selection", "")
        return selected if selected in self.candidates else ""

    def transfer_tab(self) -> None:
        """所属の確認を開閉し、同じ移管元で選んだ候補を保つ。"""

        def toggle(event: Any) -> None:
            button = event.currentTarget
            expanded = not self.expanded
            self.state["expanded"] = expanded
            ctx["workspace_lifecycle"] = self.state
            document.getElementById("unit-transfer").hidden = not expanded
            button.ariaExpanded = str(expanded).lower()

        t.button(
            "移管・削除",
            type="button",
            classes=button_classes("view"),
            id="unit-transfer-tab",
            aria_controls="unit-transfer",
            aria_expanded=str(self.expanded).lower(),
            on_click=toggle,
        )

    def change(self, event: Any) -> None:
        """移管先を変えると古い事前確認を閉じ、再表示に使わない。"""
        self.state = {
            "context": self.context,
            "selection": str(event.target.value),
            "expanded": True,
        }
        ctx["workspace_lifecycle"] = self.state
        if panel := document.getElementById("unit-lifecycle-result"):
            panel.hidden = True

    async def close(self) -> None:
        """結果を閉じ、選択は維持する。"""
        ctx["workspace_lifecycle"] = {
            "context": self.context,
            "selection": value("unit-destination"),
            "expanded": True,
        }

    async def inspect(self, transfer: bool) -> None:
        """ボタンの対象を読み取る。再試行でも確定はしない。"""
        selection = value("unit-destination")
        if transfer and selection not in self.candidates:
            raise client.InputError("移管先を選択してください")
        destination = selection if transfer else ""
        pending: dict[str, Any] = {
            "context": self.context,
            "selection": selection,
            "expanded": True,
        }

        def current() -> bool:
            return (
                (route(), viewer(), self.key) == self.context
                and ctx.get("workspace") is self.workspace
                and (self.workspace or {}).get("admin") is True
                and (ctx.get("me") or {}).get("admin") is True
                and ctx.get("workspace_lifecycle") is pending
            )

        ctx["workspace_lifecycle"] = pending
        if panel := document.getElementById("unit-lifecycle-result"):
            panel.hidden = True
        try:
            result = await organization_api.lifecycle_preview(self.key, destination)
        except client.ResponseError as exc:
            if current() and exc.status == 401:
                raise
            result = None
        if not current():
            return
        if not (
            isinstance(result, dict)
            and result.get("source") == self.key
            and "destination" in result
            and result["destination"] == (destination or None)
            and "impacts" in result
            and (result["impacts"] is None or valid_impacts(result["impacts"]))
            and isinstance(result.get("blockers"), list)
            and all(isinstance(reason, str) and reason for reason in result["blockers"])
        ):
            result = None
        pending.update(result=result, operation="移管" if transfer else "削除", destination=destination)
        self.state = pending

    def project_removal_current(self) -> bool:
        """現在の管理者が同じプロジェクト詳細を表示している場合だけ操作する。"""
        subject = viewer()
        return (
            subject is not None
            and (route(), subject, self.key) == self.context
            and ctx.get("workspace") is self.workspace
            and (self.workspace or {}).get("admin") is True
            and (ctx.get("me") or {}).get("admin") is True
        )

    def project_removal(self, remove: Callable[[], Awaitable[None]]) -> None:
        """同じプロジェクトの最新プレビューを読み、画面内で廃止を確かめる。"""
        dialog_id = "project-retirement-dialog"
        trigger_id = "project-retirement-open"
        cancel_id = "project-retirement-cancel"

        async def prepare(trigger: Any) -> None:
            if ctx["busy"] or not self.project_removal_current():
                return
            await run(self.inspect, False, trigger=trigger)
            # 読み取りで再描画するため、最新表示に属するダイアログだけを開く。
            if (
                self.project_removal_current()
                and ctx.get("workspace_lifecycle") is self.state
                and self.state.get("operation") == "削除"
                and (modal := document.getElementById(dialog_id))
                and not modal.open
            ):
                modal.showModal()
                document.getElementById(cancel_id).focus()

        def open_confirmation(event: Any) -> None:
            asyncio.ensure_future(prepare(event.currentTarget))

        def dismiss(event: Any) -> None:
            event.preventDefault()
            if not ctx["busy"]:
                document.getElementById(dialog_id).close()
                document.getElementById(trigger_id).focus()

        async def commit() -> None:
            if self.project_removal_current() and ctx.get("workspace_lifecycle") is self.state:
                await remove()

        def confirm(event: Any) -> None:
            if ctx["busy"] or not document.getElementById(dialog_id).open:
                return
            document.getElementById(dialog_id).close()
            document.getElementById(trigger_id).focus()
            asyncio.ensure_future(run(commit))

        t.button(
            "プロジェクトを削除",
            id=trigger_id,
            type="button",
            classes=button_classes("danger"),
            on_click=open_confirmation,
        )
        with t.dialog(
            id=dialog_id,
            classes="managed-grants-dialog",
            aria_labelledby="project-retirement-title",
            on_cancel=dismiss,
        ):
            t.h3("プロジェクトの廃止を確認", id="project-retirement-title")
            t.p(f"削除対象：{self.paths[self.key]}（{self.key}）")
            result = self.state.get("result") if self.state.get("operation") == "削除" else None
            t.p("現在の直接所属：" + member_count(result.get("source_member_count") if result else None))
            if result is None:
                t.p("影響件数：未確認。必要ならキャンセルして、もう一度確認してください。")
            else:
                with t.div(
                    classes="project-retirement-impacts",
                    role="region",
                    aria_label="廃止の影響内訳",
                    tabindex="0",
                ):
                    impact_details(result, transfer=False, compact=True)
            t.p("廃止した識別子は再使用できません。確定時は最新の状態で再判定します。")
            with t.div(classes="actions"):
                t.button(
                    "キャンセル",
                    id=cancel_id,
                    type="button",
                    classes=button_classes("view"),
                    on_click=dismiss,
                )
                t.button(
                    "削除する",
                    type="button",
                    classes=button_classes("danger"),
                    on_click=confirm,
                )

    def project_transfer(self, commit: Callable[[str], Awaitable[None]]) -> None:
        """同じ移管先の内部所属集計と阻害要因を、確定する前に確認する。"""
        dialog_id = "project-transfer-dialog"
        trigger_id = "project-transfer-open"
        cancel_id = "project-transfer-cancel"

        async def prepare(trigger: Any) -> None:
            if ctx["busy"] or not self.project_removal_current():
                return
            await run(self.inspect, True, trigger=trigger)
            if (
                self.project_removal_current()
                and ctx.get("workspace_lifecycle") is self.state
                and self.state.get("operation") == "移管"
                and (modal := document.getElementById(dialog_id))
                and not modal.open
            ):
                modal.showModal()
                document.getElementById(cancel_id).focus()

        def open_confirmation(event: Any) -> None:
            asyncio.ensure_future(prepare(event.currentTarget))

        def dismiss(event: Any) -> None:
            event.preventDefault()
            if not ctx["busy"]:
                document.getElementById(dialog_id).close()
                document.getElementById(trigger_id).focus()

        async def execute() -> None:
            destination = self.state.get("destination")
            result = self.state.get("result")
            if (
                self.project_removal_current()
                and ctx.get("workspace_lifecycle") is self.state
                and destination in self.candidates
                and destination == value("unit-destination")
                and result
                and not result["blockers"]
            ):
                await commit(destination)

        def confirm(event: Any) -> None:
            if ctx["busy"] or not document.getElementById(dialog_id).open:
                return
            dismiss(event)
            asyncio.ensure_future(run(execute))

        t.button(
            "プロジェクトを移管",
            id=trigger_id,
            type="button",
            classes=button_classes("danger"),
            on_click=open_confirmation,
        )
        with t.dialog(
            id=dialog_id,
            classes="managed-grants-dialog",
            aria_labelledby="project-transfer-title",
            on_cancel=dismiss,
        ):
            t.h3("プロジェクトの移管を確認", id="project-transfer-title")
            t.p(f"移管元：{self.paths[self.key]}（{self.key}）")
            target = self.state.get("destination", "")
            if target in self.candidates:
                t.p(f"移管先：{self.candidates[target]}（{target}）")
            result = self.state.get("result") if self.state.get("operation") == "移管" else None
            t.p(
                "移管後の有効な直接所属の見込み（内部記録）："
                + member_count(result.get("projected_internal_member_count") if result else None)
            )
            t.p("外部の所属は未確認です。確定時は状態を再判定します。")
            if result:
                impact_details(result, transfer=True, compact=True)
            with t.div(classes="actions"):
                t.button(
                    "キャンセル",
                    id=cancel_id,
                    type="button",
                    classes=button_classes("view"),
                    on_click=dismiss,
                )
                t.button(
                    "移管する",
                    type="button",
                    classes=button_classes("danger"),
                    disabled=not result or bool(result["blockers"]),
                    on_click=confirm,
                )

    def controls(self) -> None:
        """既存の確定ボタンから分離して事前確認を表示する。"""

        async def inspect(transfer: bool) -> None:
            await self.inspect(transfer)
            if self.open and ctx.get("workspace_lifecycle") is self.state:
                ctx["navigation_focus"] = "unit-lifecycle-result"

        with t.section(classes="workspace-lifecycle-preview", aria_label="移管・廃止の事前確認"):
            with t.div(classes="btn-grouping"):
                btn("移管の影響を確認", inspect, True, intent="view")
                btn("削除できるか確認", inspect, False, intent="view")
            if not self.open:
                return
            with t.div(id="unit-lifecycle-result", tabindex="-1", role="group", aria_label="確認結果"):
                operation = self.state["operation"]
                source = self.paths[self.key]
                destination = self.state["destination"]
                with t.div(classes="transfer-names"):
                    t.p(f"{operation}対象：{source}", role="status")
                    if destination:
                        t.p("移管先：" + self.candidates.get(destination, destination))
                if (result := self.state["result"]) is None:
                    t.p("影響を取得できませんでした。再度お試しください。", role="alert")
                else:
                    with t.div(classes="transfer-people"):
                        t.p("現在の直接所属：" + member_count(result.get("source_member_count")))
                        if destination:
                            t.p(
                                "移管先の直接所属："
                                + member_count(result.get("destination_member_count"))
                            )
                    if destination:
                        if result.get("projected_internal_member_count") is not None:
                            t.p(
                                "移管後の有効な直接所属の見込み（内部記録）："
                                + member_count(result["projected_internal_member_count"]),
                                classes="transfer-total",
                            )
                        t.p(
                            "直接所属は外部グループを含め、同じ人を1人として数えます。"
                            "移管対象の所属記録は無効分を含む内部記録の件数です。"
                            "移管後の見込みは外部グループを含みません。",
                            classes="info-line",
                        )
                    impact_details(result, transfer=bool(destination))
                    t.p("確認時点の件数です。確定時は最新の状態で再判定します。", classes="muted")
                btn("確認を閉じる", self.close, intent="view")
