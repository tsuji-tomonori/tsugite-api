"""掲載商品の編集フォームを描画する。"""

from __future__ import annotations

from typing import Any

from actions.definition_preview import DefinitionEditor
from actions.listing_editor import register, show_impact
from content.button_style import button_classes
from content.input_rules import PRODUCT_DESCRIPTION_MAX, input_rule
from content.portal_labels import LABEL
from js import document
from puepy import t
from routing.portal_navigation import registration_return
from runtime.portal_ui import ctx, route, route_params

from components import product_views
from components.controls import btn, field
from components.product_description import DescriptionPreview
from components.review_flow import flow_preview
from components.tag_picker import tag_picker

SAMPLE = """openapi: 3.0.3
info:
  title: 在庫照会
  version: 1.0.0
paths:
  /items:
    get:
      summary: 在庫一覧を取得
      responses:
        '200':
          description: 在庫一覧
  /items/{sku}:
    get:
      summary: 商品コードで在庫を取得
      parameters:
      - in: path
        name: sku
        required: true
        schema:
          type: string
        example: TS-01
      responses:
        '200':
          description: 該当商品の在庫
        '404':
          description: 商品が見つかりません
"""


def listing_identity(item: dict[str, Any], definition: DefinitionEditor | None = None) -> None:
    """商品識別子と基本情報の欄を表示する。"""
    field("API名", "name", text=item.get("name", ""))
    if item.get("slug"):
        t.p("API識別名　" + item["slug"])
    else:
        field(
            "API識別名",
            "api-slug",
            placeholder="stock-lookup",
            required=input_rule("api-slug", not bool(item)),
        )
        t.small(
            "呼び出しURLに使います。半角小文字の英字で始め、数字とハイフンも使えます。全商品で重複しない名前を指定してください。設定後は変更できません。"
        )
    source = item.get("summary", "")
    preview: DescriptionPreview

    def update_preview(event: Any) -> None:
        preview.state["text"] = str(event.target.value)

    with t.div(classes="paired-layout input-preview"):
        with t.div():
            with t.div(on_input=update_preview):
                field("用途・説明", "summary", textarea=True, text=source)
            t.small(
                f"Markdownで見出し（##、###）、箇条書き、太字、表を入力できます（{PRODUCT_DESCRIPTION_MAX:,}文字まで）。"
            )
        with t.details(classes="description-preview"):
            t.summary("説明のプレビュー")
            preview = t.description_preview(source=source)
    tag_picker(item.get("tags", []), ctx.get("policy_directory", {}).get("product_tags", {}), definition)


def show_definition_summary(text: str) -> None:
    """現在の検証結果のみをテキストで表示する。"""
    panel = document.getElementById("spec-result")
    if panel:
        panel.hidden = not text
        document.getElementById("spec-result-text").textContent = text


def inventory_form(asset: dict[str, Any] | None = None, *, state: dict[str, Any] = ctx) -> None:
    """商品情報と環境別の利用条件を入力する欄を表示する。"""
    item = asset or {}
    t.p(
        "出品する環境ごとに公開HTTPS URLを入力するか、割り当て済みの接続先を選びます。OpenAPI 3.0・3.1・3.2の定義ファイルから説明を取り込めます。",
        classes="muted",
    )

    def dirty(event: Any) -> None:
        if event.target.closest("[data-flow-trial]"):
            return
        state["editor_dirty"] = True
        panel = document.getElementById("listing-impact")
        if panel:
            panel.dataset.generation = str(int(panel.dataset.generation) + 1)
            panel.textContent = ""

    def change_target(event: Any) -> None:
        env = str(event.target.id)
        document.getElementById("conditions-" + env).hidden = not event.target.value
        configured = any(document.getElementById(key).value for key in product_views.ENV)
        status = "設定済み" if configured else "未設定"
        document.getElementById("connection-summary").textContent = "環境ごとの接続先　" + status
        document.getElementById("approval-summary").textContent = "承認条件　" + status
        public = event.target.value == product_views.PUBLIC_URL
        document.getElementById("url-field-" + env).hidden = not public
        document.getElementById("url-" + env).required = input_rule("public-base-url", public)

    with t.div(classes="box", data_editor="true", on_input=dirty, on_change=dirty):
        t.section(id="listing-errors", tabindex="-1", hidden=True, aria_label="入力エラー")
        definition = DefinitionEditor(show_definition_summary)
        listing_identity(item, definition)
        with t.label(classes="field"):
            t.span("公開責任者（空欄の場合は提供プロジェクト）")
            t.input(
                id="responsible",
                list="responsible-people",
                classes="form-control",
                placeholder="ユーザー名（メールアドレス）",
                value=item.get("responsible") or "",
                required=input_rule("responsible"),
            )
        with t.datalist(id="responsible-people"):
            for person in state.get("policy_directory", {}).get("users", []):
                t.option(person.get("full_name") or person["username"], value=person["username"])
        owners = state["me"].get("owners", [])
        if not asset and len(owners) > 1:
            field(
                "提供プロジェクト",
                "listing-owner",
                options=[("", "選択してください")] + [(o, o) for o in owners],
            )
        with t.div(classes="definition-layout"):
            with t.div(id="definition-editor"):
                with t.label(classes="field"):
                    t.span("OpenAPIファイル（YAML・JSON、500KB以内）")
                    t.input(
                        id="spec-file",
                        type="file",
                        accept=".yaml,.yml,.json",
                        required=input_rule("spec-file"),
                        classes="form-control",
                        aria_describedby="spec-status",
                        on_change=definition.changed,
                    )
                with t.label(classes="field"):
                    t.span("OpenAPI定義（貼り付け・修正）")
                    t.textarea(
                        item.get("yaml_text", SAMPLE if state["config"]["demo"] else ""),
                        id="spec",
                        required=input_rule("spec"),
                        classes="form-control",
                        aria_describedby="spec-status",
                        on_input=definition.changed,
                        on_change=definition.changed,
                    )
                t.small(
                    "パス・クエリの各入力と本文の各形式に、呼び出しに使える入力例を指定してください。"
                )
                t.p(id="spec-status", role="status", aria_live="polite")
            with t.section(id="spec-result", aria_label="定義の検証結果", hidden=True):
                t.h3("定義の検証結果")
                t.pre(id="spec-result-text")
        bindings = item.get("bindings", {})
        with t.details(id="connection-settings"):
            t.summary(
                "環境ごとの接続先　" + ("設定済み" if bindings else "未設定"), id="connection-summary"
            )
            with t.fieldset(id="listing-targets"):
                t.legend(
                    "接続先（1環境以上必須）", data_required=str(input_rule("listing-targets")).lower()
                )
                for env in product_views.ENV:
                    binding = item.get("bindings", {}).get(env, "")
                    public = binding.startswith("https://")
                    opts = [("", "指定しない"), (product_views.PUBLIC_URL, "公開HTTPS URLを入力")] + [
                        (k, k + " · " + v["owner"])
                        for k, v in state["me"]["targets"].items()
                        if v["environment"] == env
                    ]
                    field(
                        LABEL[env] + "の接続先",
                        env,
                        options=opts,
                        text=product_views.PUBLIC_URL if public else binding,
                        on_change=change_target,
                        rule="offer-target",
                    )
                    with t.div(id="url-field-" + env, hidden=not public):
                        field(
                            LABEL[env] + "の公開ベースURL",
                            "url-" + env,
                            rule="public-base-url",
                            declared=public,
                            text=binding if public else "",
                            placeholder="https://api.example.com/v1",
                        )
                        t.small(
                            "認証不要の外部APIを指定できます。このURLの後ろにOpenAPIの操作パスが付きます。"
                        )
            field(
                "接続先のベースパス（任意）",
                "base-path",
                text=item.get("base_path", ""),
                placeholder="/inventory/v1",
            )
        with t.details(id="approval-settings"):
            t.summary("承認条件　" + ("設定済み" if bindings else "未設定"), id="approval-summary")
            policy = state.get("publication_policy", {})
            if policy.get("guidelines"):
                t.h3("提供ガイドライン")
                t.p(policy["guidelines"], classes="terms-text")
            if policy.get("flow"):
                t.h3("公開承認の経路")
                flow_preview(policy["flow"], dict(product_views.approval_options()))
            else:
                t.p(
                    "公開承認の順番　"
                    + " → ".join(product_views.step_label(s) for s in policy.get("steps", ["admin"]))
                )
            for env in product_views.ENV:
                binding = bindings.get(env)
                with t.div(id="conditions-" + env, hidden=not binding):
                    product_views.offer_editor(
                        env,
                        item.get("offers", {}).get(env, {}),
                        field,
                        bool(asset),
                        state["policy_directory"]["units"],
                        asset_id=item.get("id", ""),
                        projects=state["me"].get("projects", []),
                        can_edit_lifetime=state["me"].get("scoped_write_available") is True,
                    )
        field(
            "この版の変更内容",
            "release-note",
            textarea=True,
            text=item.get("release_note", ""),
            placeholder="例：在庫照会に倉庫別の検索を追加",
        )
        if asset:
            if asset.get("publication_stage"):
                t.p(
                    "承認待ちの間に保存すると、現在の申請は終了します。再申請は最初の承認から始まります。"
                )
            t.p(
                "公開中の商品のAPI名・説明・タグだけを変えると、そのまま反映されます。"
                "仕様・接続先・ベースパス・利用条件・公開責任者・版の変更内容を変えると、再公開に承認が必要です。"
            )
            t.p(
                "仕様や接続先を変えると全環境の利用権と申請を終了します。利用条件のみの変更では、変更した環境で再申請が必要です。"
            )
        if asset and asset.get("published"):
            t.h3("保存前の変更プレビュー")
            with t.div(classes="paired-layout input-preview"):
                btn("変更の影響を確認", show_impact, definition, intent="view")
                t.p(id="listing-impact", classes="terms-text", role="status", data_generation="0")
        with t.div(classes="btn-grouping"):
            btn("変更を保存" if asset else "下書きを保存", register, False, definition, intent="execute")
            btn("保存して公開申請", register, True, definition, intent="execute")


def editor() -> None:
    """新規または既存商品の編集欄を表示する。"""
    if ctx["me"]["owners"]:
        if route() == "register" and route_params().get("version_of"):
            t.p(
                "同じ商品の新版を登録します。旧版の利用権と接続先は維持され、新版は公開後に個別の利用申請が必要です。"
            )
        if route() == "register":
            t.a("キャンセル", href="#/" + registration_return(), classes=button_classes("view"))
        inventory_form(ctx["detail"] if route().startswith("edit/") else None)
