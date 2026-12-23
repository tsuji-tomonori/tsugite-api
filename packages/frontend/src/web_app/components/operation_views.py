"""利用者ごとのAPI操作権限を表示する。"""

from __future__ import annotations

from collections.abc import Awaitable, Callable
from typing import Any

from apis import client
from apis import products as products_api
from content.button_style import button_classes
from content.portal_labels import LABEL
from js import document
from puepy import t
from runtime.portal_ui import route, viewer

from components import credential_views
from components.member_identity import person_label


def provider_view(
    asset: dict[str, Any],
    ctx: dict[str, Any],
    field: Callable[..., None],
    btn: Callable[..., object],
    load: Callable[[], Awaitable[None]],
) -> None:
    """有効な操作と権限変更の入力欄を描画する。"""
    credential_views.limit_view(ctx, field, btn, load, kind="apis", identifier=asset["id"])
    base = ctx["op_policy"]
    choices = {row["project"] + "/" + row["environment"]: row for row in base.get("shared_scopes", [])}
    identity = (route(), viewer(), asset["id"]) if choices else None
    saved_scope = ctx.get("scoped_operation_view")
    selected_scope, policy = "", base
    if identity and saved_scope and saved_scope[0] == identity and saved_scope[1] in choices:
        selected_scope, policy = saved_scope[1], saved_scope[2]
    scope = choices.get(selected_scope, {})
    can_edit = not scope or (ctx.get("me") or {}).get("scoped_write_available") is True
    operations = policy["operations"]

    async def select_scope() -> None:
        chosen = str(document.getElementById("op-scope").value)
        if chosen and chosen not in choices:
            raise client.InputError("承認済みの共有利用先を選んでください")
        loaded = await products_api.operations(asset["id"], choices[chosen]) if chosen else base
        if identity and identity == (route(), viewer(), asset["id"]):
            ctx["scoped_operation_view"] = (identity, chosen, loaded)
            ctx.pop("edit_operations", None)

    permissions = policy["permissions"]
    names = {m["subject"]: person_label(m) for m in policy["members"]}
    for subject in permissions:
        names.setdefault(subject, subject)
    draft = ctx.get("edit_operations", {})
    subject = draft.get("subject") if draft.get("api") == asset["id"] else ""
    if subject not in names:
        subject = ""

    async def choose() -> None:
        chosen = str(document.getElementById("op-person").value)
        ctx["edit_operations"] = {"api": asset["id"], "subject": chosen}

    def select_operations(read_only: bool) -> Callable[[Any], None]:
        def update(event: Any) -> None:
            for n, op in enumerate(operations):
                method = op.partition(" ")[0]
                document.getElementById(f"op-allow-{n}").checked = (
                    method in {"GET", "HEAD", "OPTIONS"} if read_only else False
                )

        return update

    async def save_selection(inherit: bool = False) -> None:
        if scope and (ctx.get("me") or {}).get("scoped_write_available") is not True:
            raise client.InputError("範囲別の操作権限は互換版の確認後に変更できます")
        if str(document.getElementById("op-person").value) != subject:
            raise client.InputError("利用者を選び直した場合は「権限を表示」を押してください")
        values = (
            None
            if inherit
            else [
                op for n, op in enumerate(operations) if document.getElementById(f"op-allow-{n}").checked
            ]
        )
        if choices and str(document.getElementById("op-scope").value) != selected_scope:
            raise client.InputError("適用範囲を選び直した場合は「範囲の権限を開く」を押してください")
        await products_api.save_operations(
            asset["id"], {"subject": subject, "operations": values, **scope}
        )
        if scope:
            refreshed = await products_api.operations(asset["id"], scope)
            if identity != (route(), viewer(), asset["id"]):
                return
            ctx["scoped_operation_view"] = (identity, selected_scope, refreshed)
        else:
            await load()
        ctx["message"] = names[subject] + " の操作権限を保存しました"

    opened_scope = identity is not None and bool(saved_scope and saved_scope[0] == identity)
    with t.details(classes="box", open=bool(subject) or opened_scope):
        t.summary("利用者ごとの操作権限")
        if choices:
            with t.section(id="operation-scope-choices", aria_label="承認済み共有利用先"):
                field(
                    "適用範囲",
                    "op-scope",
                    options=[
                        ("", "商品全体（従来の設定）"),
                        *[
                            (key, row["project"] + " · " + LABEL[row["environment"]])
                            for key, row in choices.items()
                        ],
                    ],
                    text=selected_scope,
                )
                btn("範囲の権限を開く", select_scope, intent="view")
                if scope:
                    t.p("同じ商品の" + LABEL[scope["environment"]] + "で承認済みの共有利用先")
                    with t.ul():
                        for row in choices.values():
                            if row["environment"] == scope["environment"]:
                                t.li(row["project"])
        if scope:
            t.p("選択中：" + scope["project"] + " · " + LABEL[scope["environment"]])
            t.p(
                "この商品版の選択した環境・プロジェクトにだけ追加します。商品全体の制限も引き続き有効です。"
            )
        if not names:
            t.p("対象となる利用者がいません。")
            return
        options = sorted(names.items(), key=lambda pair: (pair[1], pair[0]))
        field("対象の利用者", "op-person", options=options, text=subject or options[0][0])
        btn("権限を表示", choose, intent="view")
        if not subject:
            return
        with t.section():
            t.h3(names[subject] + " の操作")
            allowed = permissions.get(subject)
            current = (
                "APIの利用権と認証情報の範囲を継承"
                if allowed is None
                else f"個別設定 · {len(allowed)} 操作を許可"
            )
            t.p("現在の設定　" + current)
            if operations and not can_edit:
                t.p("保存済みの許可操作：" + "、".join(operations if allowed is None else allowed))
                t.small("範囲別の操作権限は互換版の確認後に変更できます。")
            if operations and can_edit:
                with t.fieldset():
                    t.legend("許可する操作")
                    with t.div(classes="btn-grouping"):
                        t.button(
                            "参照だけを選ぶ",
                            type="button",
                            classes=button_classes("view"),
                            on_click=select_operations(True),
                        )
                        t.button(
                            "すべて外す",
                            type="button",
                            classes=button_classes("view"),
                            on_click=select_operations(False),
                        )
                    for n, op in enumerate(operations):
                        credential_views.checkbox(
                            f"op-allow-{n}", op, selected=allowed is None or op in allowed
                        )
                t.p("選択をすべて外して保存すると、この利用者の呼び出しを停止します。", classes="muted")
            if can_edit and (operations or allowed is not None):
                with t.div(classes="btn-grouping"):
                    if operations:
                        btn("選んだ操作を保存", save_selection, intent="execute")
                    if allowed is not None:
                        btn("個別設定を解除して継承", save_selection, True, intent="execute")
