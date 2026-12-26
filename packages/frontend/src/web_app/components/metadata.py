"""メタデータの一覧と項目編集を表示する。"""

from __future__ import annotations

from typing import Any

from apis import client
from apis import organization as organization_api
from content.button_style import button_classes
from content.input_rules import input_rule
from js import document
from puepy import t
from routing.portal_navigation import go
from runtime.portal_ui import ctx, route, value

from components.controls import btn, field, link
from components.work_tabs import member_tabs

BUILTIN_ROUTES = {"department": "departments", "project": "projects"}


def field_list() -> None:
    """項目の種類と値の公開範囲を表示する。"""
    data = ctx.get("workspace")
    if not data:
        return
    member_tabs("metadata")
    labels = {item["key"]: item["label"] for item in data["metadata_fields"]}
    with t.section(classes="box"):
        if data["admin"]:
            with t.div(classes="directory-toolbar"):
                link("項目を追加", "metadata/create", button=True)
        with t.div(classes="resource-table"), t.table(aria_label="メタデータ項目"):
            with t.thead(), t.tr():
                for label in ("項目", "キー", "項目の種類", "値の公開範囲"):
                    t.th(label, scope="col")
                if data["admin"]:
                    t.th("設定", scope="col")
            with t.tbody():
                for item in data["metadata_fields"]:
                    key = item["key"]
                    with t.tr():
                        with t.th(scope="row"):
                            link(item["label"], BUILTIN_ROUTES.get(key, "attributes/" + key))
                        t.td(key)
                        with t.td():
                            if item["builtin"]:
                                t.span("標準項目", classes="metadata-badge")
                            else:
                                t.span("任意項目")
                        scope = "全利用者" if item["public_values"] else "所属者・管理者"
                        if source := item.get("leader_field"):
                            scope += "・所属者の" + labels[source] + "のリーダー"
                        t.td(scope)
                        if data["admin"]:
                            with t.td():
                                link("設定を編集", "metadata/edit/" + key)

    if data["admin"] and "product_tags" in data:
        asset_tag_editor(data["product_tags"])


def value_scope_editor(item: dict[str, Any], data: dict[str, Any]) -> None:
    """任意属性の選んだ値だけの公開条件を編集する。"""
    units = {u["id"]: u["name"] for u in data["units"] if u["kind"] == item["key"]}
    if not units:
        return
    overrides = item.get("value_scopes", {})
    initial = next(iter(units))
    can_edit = (ctx.get("me") or {}).get("scoped_write_available") is True

    def select_value(event: Any) -> None:
        document.getElementById("metadata-value-scope").value = overrides.get(
            str(event.target.value), "inherit"
        )

    async def save_scope() -> None:
        if not can_edit:
            raise client.InputError("個別の公開条件は互換版の確認後に変更できます")
        selected = value("metadata-value-id")
        if selected not in units:
            raise client.InputError("設定する属性値を確認してください")
        await organization_api.save_field(
            item["key"],
            {"label": item["label"], "value_id": selected, "value_scope": value("metadata-value-scope")},
        )
        await go("metadata")
        ctx["message"] = "選択した属性値の公開条件を保存しました"

    with t.section(classes="box", aria_label="属性値ごとの公開条件"):
        t.h2("属性値ごとの公開条件")
        t.p("選択した値の名称の公開条件だけを変更します。")
        field(
            "対象の値",
            "metadata-value-id",
            options=list(units.items()),
            text=initial,
            on_change=select_value,
        )
        field(
            "選んだ値の名称を見られる人",
            "metadata-value-scope",
            options=[
                ("inherit", "項目の設定を使用"),
                ("assigned", "所属者・管理者"),
                ("all", "全利用者"),
                *[
                    ("leader:" + f["key"], "所属者・管理者・所属者の" + f["label"] + "のリーダー")
                    for f in data["metadata_fields"]
                ],
            ],
            text=overrides.get(initial, "inherit"),
            disabled=not can_edit,
        )
        t.p(
            "名簿は管理権限のある人と本人に限定されます。リーダー指定時は担当するメンバーの所属だけを表示します。"
        )
        t.p("名称の公開によって、他の人の名簿、管理権限やAPIの利用権が開放されることはありません。")
        if can_edit:
            btn("選んだ値の公開条件を保存", save_scope, intent="execute")
        else:
            t.small("個別の公開条件は互換版の確認後に変更できます。保存済みの条件は適用されます。")


def asset_tag_editor(dictionary: dict[str, Any]) -> None:
    """商品タグの名前と分類例を編集する。"""

    async def save() -> None:
        definitions = {}
        for line in value("product-tag-dictionary").splitlines():
            if not line.strip():
                continue
            name, separator, description = line.partition("｜")
            name = name.strip()
            if not separator or not name or not description.strip() or name in definitions:
                raise client.InputError(
                    "各行に重複しないタグ名と説明を全角の｜で区切って入力してください"
                )
            definitions[name] = description.strip()
        saved = await organization_api.save_asset_tags(
            {
                "revision": dictionary["revision"],
                "definitions": definitions,
                "allow_custom": value("product-tag-policy") == "allow",
            }
        )
        ctx["workspace"]["product_tags"] = saved
        ctx["message"] = "商品タグの分類辞書を保存しました"

    with t.section(classes="box"):
        t.h2("商品タグの自動分類")
        field(
            "タグ名｜説明・代表語（1行に1件）",
            "product-tag-dictionary",
            textarea=True,
            text="\n".join(
                name + "｜" + description for name, description in dictionary["definitions"].items()
            ),
            placeholder="配送｜配達 送り状 shipment delivery",
        )
        t.p("公開時に商品名・説明・OpenAPIと照合します。変更は次の公開から適用されます。")
        field(
            "未登録タグの扱い",
            "product-tag-policy",
            options=[("allow", "未登録タグを許可"), ("restrict", "辞書のタグのみ")],
            text="allow" if dictionary.get("allow_custom", True) else "restrict",
        )
        t.small("この設定は、新しく商品に追加するタグに適用されます。")
        btn("分類辞書を保存", save, intent="execute")


def field_editor() -> None:
    """メタデータの項目設定を描画する。"""
    data = ctx.get("workspace")
    if not data or not data["admin"]:
        t.p("項目の設定には管理者の権限が必要です。")
        return
    parts = route().split("/")
    fields = {item["key"]: item for item in data["metadata_fields"]}
    editing = len(parts) == 3 and parts[1] == "edit"
    item = fields.get(parts[-1], {}) if editing else {}
    if parts != ["metadata", "create"] and (not editing or not item):
        t.p("編集できる項目が見つかりません。")
        return

    member_tabs("metadata")
    with t.div(classes="work-pair destination-layout metadata-settings"):
        with t.nav(classes="work-panel destinations", aria_label="属性の設定先"):
            with t.h2():
                t.span("属性一覧")
                t.small(f"{len(fields)} 件")
            with t.div(classes="destination-list"):
                for key, option in fields.items():
                    with t.a(
                        href="#/metadata/edit/" + key,
                        classes=button_classes("view"),
                        data_icon="team",
                        aria_current="page" if key == item.get("key") else "false",
                    ):
                        with t.span():
                            t.strong(option["label"])
                            t.small("標準項目" if option.get("builtin") else "任意項目")
        with t.div(classes="metadata-panels"):
            field_settings(item, data, fields, editing)


def field_settings(
    item: dict[str, Any], data: dict[str, Any], fields: dict[str, Any], editing: bool
) -> None:
    """選択中の項目と個別の値に対する公開条件を分けて表示する。"""

    async def save() -> None:
        key = item["key"] if editing else value("metadata-key")
        label = item["label"] if item.get("builtin") else value("metadata-label")
        if not key or not label:
            raise client.InputError("項目名とキーを入力してください")
        if not editing and key in fields:
            raise client.InputError("このキーは使われています")
        scope = value("metadata-scope")
        await organization_api.save_field(
            key,
            {
                "label": label,
                "public_values": scope == "all",
                "leader_field": scope.removeprefix("leader:") if scope.startswith("leader:") else "",
            },
        )
        await go("metadata")
        ctx["message"] = "メタデータ項目を保存しました"

    with t.section(classes="box work-panel destination-form"):
        t.h2(item["label"] + "の公開範囲" if editing else "項目を追加", data_icon="team")
        if item.get("builtin"):
            t.p("項目名　" + item["label"])
        else:
            field(
                "項目名",
                "metadata-label",
                text=item.get("label", ""),
                placeholder="例　雇用区分",
                required=input_rule("metadata-label"),
            )
        if editing:
            t.p("キー　" + item["key"])
        else:
            field(
                "キー",
                "metadata-key",
                placeholder="例　employment-type",
                required=input_rule("metadata-key"),
            )
        scope = "all" if item.get("public_values") else "assigned"
        if source := item.get("leader_field"):
            scope = "leader:" + source
        field(
            "値の名称を見られる人",
            "metadata-scope",
            options=[
                ("assigned", "所属者・管理者"),
                ("all", "全利用者"),
                *[
                    ("leader:" + key, "所属者・管理者・所属者の" + source["label"] + "のリーダー")
                    for key, source in fields.items()
                ],
            ],
            text=scope,
        )
        t.p("リーダーには、担当するグループとその配下のメンバーが所属している値が見えます。")
        with t.div(classes="btn-grouping destination-actions"):
            btn("保存", save, intent="execute")
            link("キャンセル", "metadata", button=True)
    if editing and not item.get("builtin"):
        value_scope_editor(item, data)
