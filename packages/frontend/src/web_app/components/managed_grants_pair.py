"""提供者の共有利用権を比較し、同じ対象の確認と確定結果を表示する。"""

from __future__ import annotations

import asyncio
from collections.abc import Callable
from functools import partial
from typing import Any

from actions.managed_grant_review import ManagedGrantComparison
from content.button_style import ButtonIntent, button_classes
from content.input_rules import input_rule
from content.portal_labels import LABEL
from js import document, window
from puepy import t
from routing.portal_navigation import load
from runtime.portal_ui import ctx, render, route, run

from components.managed_grant_group import (
    GrantReview,
    ProviderScope,
    Revocation,
    SharedGrant,
    group_members,
    provider_scope,
)

_DIALOG = "managed-grants-revoke-dialog"
_REASON = "managed-grants-revoke-reason"
_CONFIRM = "managed-grants-revoke-confirm"
_BACK = "managed-grants-revoke-back"
_OPEN = "managed-grants-revoke-open"
_SELECTION = "managed-grants-selection"
_COMPARISON = "managed-grants-comparison"
_HEADING = "managed-grants-comparison-heading"
_RECEIPT = "managed-grants-receipt"


def _focus(node_id: str) -> None:
    if node := document.getElementById(node_id):
        node.focus()


def _button(
    label: str,
    handler: Callable[[Any], None] | None,
    *,
    intent: ButtonIntent = "view",
    **attrs: Any,
) -> None:
    t.button(
        label,
        type="button",
        classes=button_classes(intent),
        **({"on_click": handler} if handler is not None else {}),
        **attrs,
    )


def _scope() -> ProviderScope | None:
    scope = provider_scope(ctx.get("me") or {})
    if (
        scope is not None
        and route() == "managed-grants"
        and ctx.get("loaded_hash") == str(window.location.hash)
    ):
        return scope
    return None


class ComparisonPage:
    """現在のDOM表示にだけ、選択と確定前の確認を結び付ける。"""

    def __init__(self) -> None:
        self.origin = str(window.location.hash)
        self.comparison = ManagedGrantComparison(self.scope)
        self.dialog: Revocation | None = None
        self.submitting = False

    def scope(self) -> ProviderScope | None:
        """この表示の同じURLと利用者に限って取得・表示を許可する。"""
        if ctx.get("managed_grants_compare") is self and str(window.location.hash) == self.origin:
            return _scope()
        return None

    def dispose(self) -> None:
        """離脱時に選択と理由欄を破棄し、前の画面に戻して表示しない。"""
        self.comparison.invalidate()
        self.dialog = None
        self.submitting = False
        if document is not None:
            if reason := document.getElementById(_REASON):
                reason.value = ""
            if (modal := document.getElementById(_DIALOG)) and modal.open:
                modal.close()
            if panel := document.getElementById(_COMPARISON):
                panel.hidden = True

    def select_grant(self, grant: SharedGrant, event: Any) -> None:
        """取得済み一覧の選択を対象詳細に反映し、見出しへ移動する。"""
        if (
            not ctx["busy"]
            and self.scope() is not None
            and (review := self.comparison.review) is not None
            and review.select_grant(grant)
        ):
            render()
            _focus(_SELECTION)

    def back(self, event: Any) -> None:
        """一時結果を閉じ、同じ比較の選択一覧へ戻る。"""
        if (
            not ctx["busy"]
            and self.scope() is not None
            and (review := self.comparison.review) is not None
            and review.clear_selection()
        ):
            render()
            _focus(_HEADING)

    def open_dialog(self, event: Any) -> None:
        """画面内の確認を開き、最初に入力する理由にフォーカスを移す。"""
        if (
            ctx["busy"]
            or self.scope() is None
            or (review := self.comparison.review) is None
            or (modal := document.getElementById(_DIALOG)) is None
            or (dialog := review.open()) is None
        ):
            return
        self.dialog = dialog
        modal.showModal()
        _focus(_REASON)

    def cancel(self, event: Any) -> None:
        """戻るとEscは確定せず、同じ対象の取消ボタンへ戻る。"""
        event.preventDefault()
        dialog = self.dialog
        review = self.comparison.review
        if not self.submitting and dialog is not None and review is not None and review.cancel(dialog):
            self.dialog = None
            document.getElementById(_DIALOG).close()
            _focus(_OPEN)

    def submit(self, event: Any) -> None:
        """理由を確認後、一度だけ現在のダイアログから送信する。"""
        event.preventDefault()
        dialog = self.dialog
        if dialog is None or self.submitting or ctx["busy"] or self.scope() is None:
            return
        reason = document.getElementById(_REASON)
        value = str(reason.value).strip()
        error = document.getElementById("managed-grants-revoke-error")
        if not 1 <= len(value) <= 1000:
            error.textContent = "取消理由を1〜1000文字で入力してください。"
            reason.setAttribute("aria-invalid", "true")
            reason.focus()
            return
        error.textContent = ""
        reason.removeAttribute("aria-invalid")
        self.submitting = True
        reason.readOnly = True
        document.getElementById(_BACK).disabled = True
        document.getElementById(_CONFIRM).disabled = True
        document.getElementById("managed-grants-revoke-progress").textContent = "確認中です。"
        asyncio.ensure_future(self.confirm_and_focus(dialog, value))

    async def confirm_and_focus(self, dialog: Revocation, reason: str) -> None:
        """完了時に、まだ同じ画面の結果を読める場合だけフォーカスする。"""
        await run(self.confirm, dialog, reason)
        if self.scope() is not None:
            _focus(_RECEIPT)
        elif ctx.get("managed_grants_focus_return") is self:
            ctx.pop("managed_grants_focus_return")
            _focus("managed-grants-reload")
            _focus("managed-grants-open-comparison")

    async def confirm(self, dialog: Revocation, reason: str) -> None:
        """既存の一覧と照合した結果だけを、この画面に反映する。"""
        try:
            result = await self.comparison.confirm(dialog, reason)
        finally:
            self.dialog = None
            self.submitting = False
            if self.scope() is not None and (modal := document.getElementById(_DIALOG)) and modal.open:
                modal.close()
        if self.scope() is None:
            return
        if result.rows is not None:
            ctx["managed_grants"] = result.rows
        if result.status == "confirmed":
            return
        ctx.pop("managed_grants_compare", None)
        ctx["managed_grants_focus_return"] = self
        self.dispose()
        if result.status == "unverified":
            ctx.update(
                message="取消結果を照合できませんでした。最新の一覧を表示しています。", error=True
            )
        elif result.status == "not-sent":
            ctx.update(message="担当範囲を確認できなかったため、取り消していません。", error=True)
        elif result.status != "ignored":
            ctx.pop("managed_grants", None)
            ctx["managed_grants_needs_read"] = True


def _comparison_click(rows: list[dict[str, Any]], event: Any) -> None:
    asyncio.ensure_future(_open_and_focus(rows, event.currentTarget))


async def _open_and_focus(rows: list[dict[str, Any]], trigger: Any) -> None:
    await run(_open, rows, trigger=trigger)
    if _scope() is not None:
        _focus(_HEADING)


async def _open(rows: list[dict[str, Any]]) -> None:
    if _scope() is None or ctx.get("managed_grants") is not rows:
        return
    page = ComparisonPage()
    ctx["managed_grants_compare"] = page
    try:
        result = await page.comparison.open(rows)
    finally:
        if ctx.get("managed_grants_compare") is page and page.comparison.review is None:
            ctx.pop("managed_grants_compare", None)
            page.dispose()
    if result == "fallback":
        ctx.update(message="共有利用権を比較できません。通常の一覧を表示しています。", error=True)
    elif result == "stale" and _scope() is not None and ctx.get("managed_grants") is rows:
        ctx.pop("managed_grants", None)
        ctx["managed_grants_needs_read"] = True


def _close_comparison(page: ComparisonPage, event: Any) -> None:
    if not ctx["busy"] and page.scope() is not None:
        ctx.pop("managed_grants_compare", None)
        page.dispose()
        render()
        _focus("managed-grants-open-comparison")


def _reload_clicked(event: Any) -> None:
    asyncio.ensure_future(run(load, trigger=event.currentTarget))


def comparison_view(rows: list[dict[str, Any]]) -> bool:
    """従来一覧を維持し、同じ表示の単独提供者に必要な入口だけを追加する。"""
    if ctx.get("managed_grants_needs_read"):
        t.p("現在の状態を確認できませんでした。一覧を読み直してから操作してください。", role="status")
        _button(
            "利用権を読み直す",
            _reload_clicked,
            id="managed-grants-reload",
        )
        return True
    if _scope() is None:
        return False
    page = ctx.get("managed_grants_compare")
    if isinstance(page, ComparisonPage) and page.scope() is not None:
        if (review := page.comparison.review) is not None:
            _comparison(page, review)
            return True
    if sum(row.get("subject") is None for row in rows) >= 2:
        _button(
            "同じ商品・環境の利用権を比較",
            lambda event: _comparison_click(rows, event),
            id="managed-grants-open-comparison",
        )
    return False


def _comparison(page: ComparisonPage, review: GrantReview) -> None:
    with t.section(id=_COMPARISON, aria_labelledby=_HEADING):
        t.h2("共有利用権の比較", id=_HEADING, tabindex="-1")
        _button("通常の一覧に戻る", lambda event: _close_comparison(page, event))
        selected = review.receipt.revoked if review.receipt is not None else review.selected
        if selected is None:
            _choices(page, review)
        else:
            with t.div(classes="managed-grants-pair managed-grants-pair--selected"):
                _members(page, review, selected)
                _show_selection(page, review, selected)


def _choices(page: ComparisonPage, review: GrantReview) -> None:
    t.p("同じ商品・環境で比較するプロジェクトを選びます。")
    keys = dict.fromkeys(grant.group for grant in review.grants)
    rendered = False
    for key in keys:
        members = group_members(review.grants, key)
        if len(members) < 2:
            continue
        rendered = True
        with t.div(classes="box"):
            t.h3(f"{members[0].asset_name} · {LABEL[key.environment]}")
            with t.ul(classes="managed-grants-members"):
                for grant in members:
                    with t.li():
                        _button(
                            grant.project_name,
                            partial(page.select_grant, grant),
                            data_grant_row=grant.id,
                        )
    if not rendered:
        t.p("比較できる共有利用権はありません。通常の一覧から現在の権限を確認できます。")


def _members(page: ComparisonPage, review: GrantReview, selected: SharedGrant) -> None:
    members = group_members(review.grants, selected.group)
    with t.section(classes="box managed-grants-members-panel", aria_label="同じ商品・環境の共有利用権"):
        t.h3("共有利用権")
        with t.ul(classes="managed-grants-members"):
            visible = (
                sorted((*members, selected), key=lambda row: row.project) if review.receipt else members
            )
            for row in visible:
                active = row.id == selected.id
                with t.li():
                    if review.receipt is None or (not active and len(members) >= 2):
                        _button(
                            row.project_name,
                            partial(page.select_grant, row),
                            aria_pressed="true" if active else "false",
                            data_grant_selected="true" if active else "false",
                            data_grant_row=row.id,
                        )
                    else:
                        t.span(
                            row.project_name,
                            data_grant_selected="true" if active else "false",
                            data_grant_row=row.id,
                        )
                    t.p("取消済み" if active and review.receipt is not None else "承認済みの利用権")


def _show_selection(page: ComparisonPage, review: GrantReview, grant: SharedGrant) -> None:
    revoked = review.receipt is not None
    with t.section(classes="box", id=_SELECTION, aria_label="選択したプロジェクト", tabindex="-1"):
        t.h3(grant.project_name)
        with t.dl(classes="managed-grants-fields"):
            for label, text in (
                ("商品", grant.asset_name),
                ("環境", LABEL[grant.group.environment]),
                ("利用プロジェクト", grant.project_name),
                ("対象", "プロジェクト全体"),
                ("状態", "取消済み" if revoked else "承認済みの利用権"),
            ):
                t.dt(label)
                t.dd(text)
        others = group_members(review.grants, grant.group)
        if other_names := [row.project_name for row in others if row.id != grant.id]:
            t.p("この操作の対象外：" + "、".join(other_names))
        _button("比較対象の一覧に戻る", page.back, id="managed-grants-comparison-back")
        if revoked:
            t.p(
                "選択した共有利用権を取り消しました。",
                id=_RECEIPT,
                tabindex="-1",
                role="status",
                classes="notice",
            )
        else:
            _button("権限を取り消す", page.open_dialog, id=_OPEN, intent="danger")
            _confirm_dialog(page, grant)


def _modal_keyboard(event: Any) -> None:
    if event.key == "Escape" and not event.isComposing:
        event.stopPropagation()


def _confirm_dialog(page: ComparisonPage, grant: SharedGrant) -> None:
    with t.dialog(
        id=_DIALOG,
        classes="managed-grants-dialog",
        aria_labelledby="managed-grants-revoke-title",
        aria_describedby="managed-grants-revoke-impact",
        on_cancel=page.cancel,
        on_keydown=_modal_keyboard,
    ):
        t.h3("共有利用権を取り消しますか？", id="managed-grants-revoke-title")
        t.p(f"{grant.asset_name} · {LABEL[grant.group.environment]} · {grant.project_name}")
        t.p(
            "このプロジェクト全体が、この利用権でAPIを呼び出せなくなります。"
            "他のプロジェクトの利用権は、この操作の対象外です。",
            id="managed-grants-revoke-impact",
        )
        with t.form(on_submit=page.submit):
            with t.label(classes="field"):
                t.span("取消理由", id="managed-grants-revoke-reason-label")
                t.textarea(
                    id=_REASON,
                    classes="form-control",
                    aria_labelledby="managed-grants-revoke-reason-label",
                    aria_describedby="managed-grants-revoke-error",
                    required=input_rule("decision-reason"),
                )
            t.p("", id="managed-grants-revoke-error", role="alert")
            t.p("", id="managed-grants-revoke-progress", role="status")
            with t.div(classes="actions"):
                _button("戻る", page.cancel, id=_BACK)
                t.button("取り消しを確定", id=_CONFIRM, type="submit", classes=button_classes("danger"))
