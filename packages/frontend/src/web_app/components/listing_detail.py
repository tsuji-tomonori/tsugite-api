"""API商品詳細の公開設定と仕様を表示する。"""

from __future__ import annotations

from typing import Any
from urllib.parse import urlencode

from actions.listing_data import publication, review_publication
from actions.listing_detail import (
    change_suspension,
    confirm_delete_listing,
    delete_listing,
    save_policy,
    stop_confirmed_api,
)
from content.application_status import active_applications, application_targets
from content.button_style import ButtonIntent, button_classes
from content.input_rules import input_rule
from content.openapi_fields import resolve
from content.portal_labels import LABEL
from content.product_sdk import generate
from js import document, window
from puepy import t
from puepy.core import Component
from routing.inventory_selection import choose_inventory_detail, current_selection
from routing.portal_navigation import go, load
from runtime.portal_download import save_blob
from runtime.portal_ui import action, ctx
from runtime.request_history import console_url

from components import api_docs, operation_views, product_views
from components.controls import btn, field, link
from components.operation_area import operation_area
from components.page_heading import page_heading
from components.product_description import asset_description
from components.published_version_compare import version_compare
from components.review_flow import flow_preview
from components.stop_reason import stop_reason_field, stop_reason_reference
from components.traffic_limits import limits_form


def policy_form(
    asset: dict[str, Any],
    rules: dict[str, Any],
    tree: list[dict[str, Any]],
    *,
    expanded: bool = False,
    fields: tuple[()] | list[dict[str, Any]] = (),
) -> None:
    """公開範囲の編集欄を描画する。"""
    with t.details(classes="box", id="api-visibility", open=expanded):
        t.summary("公開範囲と承認ルール")
        field(
            "カタログの公開範囲",
            "policy-visibility",
            options=[("all", "全員"), ("restricted", "選択した所属だけ")],
            text=rules["visibility"],
        )
        for key, label, kind in (
            ("projects", "公開先プロジェクト", "project"),
            ("departments", "公開先部署", "department"),
            ("auto_departments", "自動承認する申請者の部署", "department"),
            ("delegates", "判断を委任する部署のリーダー", "department"),
        ):
            with t.fieldset():
                t.legend(label)
                for u in tree:
                    if u["kind"] == kind:
                        with t.label(classes="scope-choice"):
                            t.input(
                                type="checkbox",
                                name="policy-" + key,
                                value=u["id"],
                                checked=u["id"] in rules[key],
                                required=input_rule("policy-unit"),
                            )
                            t.span(u["name"])
        values = {u["id"]: u for u in tree}
        field_labels = {f["key"]: f["label"] for f in fields if not f["builtin"]}
        defaults = {f["key"]: f["public_values"] for f in fields if not f["builtin"]}
        selected = set(rules.get("metadata_values", []))
        choices = selected | {
            key
            for key, u in values.items()
            if u["kind"] in field_labels and u.get("public_value", defaults[u["kind"]])
        }
        if choices:
            with t.fieldset():
                t.legend("公開先のメタデータ（いずれかの値に所属）")
                for key in sorted(choices):
                    unit = values.get(key, {})
                    with t.label(classes="scope-choice"):
                        t.input(
                            type="checkbox",
                            name="policy-metadata_values",
                            value=key,
                            checked=key in selected,
                            required=input_rule("policy-metadata"),
                        )
                        t.span(
                            " / ".join(
                                filter(None, [field_labels.get(unit.get("kind")), unit.get("name", key)])
                            )
                        )
        field(
            "自動承認する役職（複数はカンマ区切り）",
            "policy-titles",
            text=", ".join(rules["auto_titles"]),
        )
        t.p(
            "部署は子孫部署を含みます。申請者の部署または役職が一致すれば自動承認し、それ以外は提供者か委任先のリーダーが判断します。"
        )
        btn("公開・承認条件を保存", save_policy, asset, intent="execute")


def download_spec(asset: dict[str, Any]) -> None:
    """商品のOpenAPI定義を保存する。"""
    parts = window.Array.new()
    parts.push(asset["yaml_text"])
    options = window.Object.new()
    options.type = "application/yaml"
    save_blob(window.Blob.new(parts, options), asset["name"] + ".openapi.yaml")


def download_sdk(asset: dict[str, Any]) -> None:
    """公開版のPython SDKを保存する。"""
    parts = window.Array.new()
    parts.push(generate(asset))
    save_blob(window.Blob.new(parts), "tsugite_client.py")


def draft_publication_preview(a: dict[str, Any]) -> None:
    """保存した同じ下書きの仕様と、次回の公開承認経路を確定前に示す。"""
    if not (policy := a.get("draft_publication_policy")) or a["published"] or a.get("publication_stage"):
        return
    spec = a.get("spec") or {}
    operations = 0
    for raw in spec.get("paths", {}).values():
        item = resolve(spec, raw)
        if isinstance(item, dict):
            operations += sum(method in item for method in api_docs.METHODS)
    environments = "・".join(LABEL.get(key, key) for key in a.get("environments", ()))
    with t.section(classes="box", aria_label="保存した下書きの公開内容"):
        t.h3("保存した下書きの公開内容")
        t.p("対象環境　" + (environments or "未設定"))
        t.p(f"版 {spec.get('info', {}).get('version') or '未設定'}")
        t.p(f"OpenAPI {spec.get('openapi') or '未設定'} / {operations}操作")
        if flow := policy.get("flow"):
            t.h4("公開承認の経路")
            flow_preview(flow, dict(product_views.approval_options()), show_diagram=False)
        elif steps := policy.get("steps"):
            t.h4("公開承認の経路")
            t.p(" → ".join(product_views.step_label(step) for step in steps))
        t.p("公開申請を送信すると、その時点の承認経路が記録されます。")


def publication_actions(a: dict[str, Any]) -> None:
    """公開状態に応じた管理操作を表示する。"""
    draft_publication_preview(a)
    with t.div(
        classes="btn-grouping publication-actions"
        if a["published"] and ctx.get("api_list_origin", "").partition("?")[0] == "inventory"
        else "btn-grouping"
    ):
        btn("内容を編集", go, "edit/" + a["id"], intent="view")
        if not a["published"] and not a.get("publication_stage"):
            btn("公開申請する", publication, a, intent="execute")
    with operation_area("掲載の取下げ・削除"):
        if a["published"] or a.get("publication_stage"):
            btn(
                "掲載を取り下げる" if a["published"] else "公開申請を取り下げる",
                publication,
                a,
                intent="danger",
            )
        if a.get("provider_version_status"):
            version_delete_dialog(a)
        else:
            btn("APIを削除", delete_listing, a, intent="danger")


def version_status_lines(status: dict[str, Any]) -> None:
    """各環境の権利レコード数を確認できるが、全員の移行は推定しない。"""
    for environment, row in status.items():
        t.h4(LABEL.get(environment, environment))
        count = row.get("effective_records")
        t.p("現在有効な利用権レコード：" + (str(count) + "件" if type(count) is int else "未確認"))
        t.p("承認済みの利用権レコード：" + str(row["approved_records"]) + "件")
        t.p("申請受付：" + ("対象の掲載あり" if row["accepting_requests"] else "受付終了"))
        t.p("旧版の提供期間：" + ("終了" if row["deadline_reached"] else "期限未到達"))
        if row.get("successor"):
            t.p(
                "指定の後継版：" + ("公開・提供確認済み" if row["successor_published"] else "提供未確認")
            )
            link("指定の後継版を開く", "api/" + row["successor"])
        t.p("確認時刻：" + row["as_of"] + "（UTC）")
    t.p("利用権レコードは、個々の利用者の実行可否や全員が移行済みであることを示しません。")


def version_delete_dialog(asset: dict[str, Any]) -> None:
    """対象の版と全環境の影響を同じ画面で確認してから削除する。"""
    modal = "version-delete-dialog"

    def show(_event: Any) -> None:
        if not ctx["busy"]:
            document.getElementById(modal).showModal()

    def cancel(event: Any) -> None:
        event.preventDefault()
        if not ctx["busy"]:
            document.getElementById(modal).close()

    def submit(event: Any) -> None:
        event.preventDefault()
        if not ctx["busy"]:
            action(confirm_delete_listing, asset)(event)

    t.button("APIを削除", type="button", classes=button_classes("danger"), on_click=show)
    with t.dialog(
        id=modal,
        classes="managed-grants-dialog",
        aria_labelledby="version-delete-title",
        on_cancel=cancel,
    ):
        t.h3("削除対象の確認", id="version-delete-title")
        t.p(f"削除するAPI：{asset['name']}（ID：{asset['id']}）")
        version = (asset.get("spec") or {}).get("info", {}).get("version")
        if version:
            t.p("API仕様の版：" + str(version))
        version_status_lines(asset["provider_version_status"])
        t.p("対象版の全環境で既存の利用権と審査中の利用申請を終了します。監査記録は保持します。")
        t.p("この操作は元に戻せません。後継版や別の商品は削除されません。")
        with t.form(on_submit=submit), t.div(classes="actions"):
            t.button("キャンセル", type="button", classes=button_classes("view"), on_click=cancel)
            t.button("削除する", type="submit", classes=button_classes("danger"))


def docs_actions(a: dict[str, Any], me: dict[str, Any], rights: list[dict[str, Any]]) -> None:
    """利用申請と定義の取得を案内する。"""
    with t.div(classes="btn-grouping docs-actions"):
        active = active_applications(a, rights, me["subject"])
        provider = ctx.get("api_list_origin", "").partition("?")[0] == "inventory"
        primary: ButtonIntent = "view" if provider else "execute"
        targets = set(application_targets(a, me))
        rejected: dict[tuple[str, bool, str], dict[str, Any]] = {}
        for row in rights:
            target = (row["project"], bool(row.get("subject")), row["environment"])
            if (
                row["asset_id"] == a["id"]
                and row["status"] == "rejected"
                and (row.get("applicant") or row.get("subject")) == me["subject"]
                and target in targets
                and target not in active
            ):
                rejected.setdefault(target, row)
        for (project, personal, env), status in active.items():
            if (project, personal, env) not in targets:
                continue
            label = f"{project}・{'個人' if personal else '共有'}・{LABEL.get(env, env)}"
            if status == "approved" and not a.get("suspended"):
                t.a(
                    label + "で試す",
                    href="#/" + console_url(a["id"], "", env, project),
                    classes=button_classes(primary),
                )
            elif status == "pending":
                t.a(label + "の審査状況を確認する", href="#/mine", classes=button_classes(primary))
        for (project, personal, env), row in rejected.items():
            if a["published"]:
                label = f"{project}・{'個人' if personal else '共有'}・{LABEL.get(env, env)}"
                if row.get("decision_reason"):
                    t.p(label + "の却下理由　" + row["decision_reason"])
                t.a(
                    label + "の内容を修正して再申請",
                    href="#/apply/" + a["id"] + "?" + urlencode({"reapply": row["id"]}),
                    classes=button_classes(primary),
                )
        if a["published"] and targets.difference(active, rejected):
            label = "別の環境・申請対象を選ぶ" if active or rejected else "利用申請へ進む"
            t.a(
                label,
                href="#/apply/" + a["id"],
                classes=button_classes("view" if active or rejected else primary),
            )
        if a["published"] and a.get("releases"):
            t.button(
                "Python SDKをダウンロード",
                type="button",
                classes=button_classes("view"),
                on_click=lambda event: download_sdk(a),
            )
        t.button(
            "OpenAPI定義をダウンロード（YAML）",
            type="button",
            classes=button_classes("view"),
            on_click=lambda event: download_spec(a),
        )
        if a["published"]:
            link("提供元に問い合わせる", "provider-inquiries/create/" + a["id"], button=True)


def detail_page() -> None:
    """商品情報・仕様・操作権限を組み立てる。"""
    a = ctx["detail"]
    if not a:
        page_heading("APIの詳細")
        t.p("APIを読み込み中…")
        return
    page_heading(a["name"])
    if (selected := current_selection()) is not None:
        with t.div(classes="paired-layout catalog-detail-layout"):
            with t.nav(classes="paired-list box", aria_label="提供するAPIの一覧"):
                for row in selected.listing.rows:
                    key = row["id"]
                    attrs = {"aria_current": "page"} if key == a["id"] else {}
                    t.a(
                        row["name"],
                        href="#/api/" + key,
                        on_click=lambda event, asset_id=key: choose_inventory_detail(asset_id, event),
                        **attrs,
                    )
            with t.div(classes="catalog-detail-main"):
                detail_body(a)
        return
    if not ctx.get("catalog_detail_origin"):
        detail_body(a)
        return
    with t.div(classes="paired-layout catalog-detail-layout"):
        t.catalog_detail_panel(asset_id=a["id"], classes="paired-list box", aria_label="検索結果")
        with t.div(classes="catalog-detail-main"):
            detail_body(a)


@t.component()
class CatalogDetailPanel(Component):
    enclosing_tag = "nav"
    props = ["asset_id"]
    asset_id: str

    def populate(self) -> None:
        """補助一覧を表示し、応答前には商品詳細を全幅で使えるようにする。"""
        if not (rows := ctx.get("catalog_detail_rows")):
            return
        t.h2("検索結果")
        for row in rows:
            t.a(
                row["name"],
                href="#/api/" + row["id"],
                **({"aria_current": "page"} if row["id"] == self.asset_id else {}),
            )

    def on_ready(self) -> None:
        """補助一覧が届いたときに、操作中の詳細全体を描画し直さない。"""
        ctx["catalog_detail_panel"] = self


def api_stop_dialog(asset: dict[str, Any]) -> None:
    """管理者に停止する商品版・全利用者への影響・理由を同じ確認画面で示す。"""
    modal_id = "asset-stop-dialog"

    def show(_event: Any) -> None:
        if not ctx["busy"]:
            document.getElementById(modal_id).showModal()
            document.getElementById("stop-reason").focus()

    def cancel(event: Any) -> None:
        event.preventDefault()
        if not ctx["busy"]:
            document.getElementById(modal_id).close()

    def submit(event: Any) -> None:
        event.preventDefault()
        if not ctx["busy"]:
            action(stop_confirmed_api, asset)(event)

    t.button("APIへのアクセスを一時停止", type="button", classes=button_classes("danger"), on_click=show)
    with t.dialog(
        id=modal_id,
        classes="managed-grants-dialog",
        aria_labelledby="asset-stop-title",
        on_cancel=cancel,
    ):
        t.h3("APIへのアクセスを一時停止しますか？", id="asset-stop-title")
        t.p("対象：" + asset["name"])
        if version := (asset.get("spec") or {}).get("info", {}).get("version"):
            t.p("API仕様の版：" + str(version))
        t.p("対象のAPI版を使う、全環境のすべての利用者に影響します。")
        t.p("掲載状態や個別の利用権は変更せず、通知も送信しません。")
        with t.form(on_submit=submit):
            stop_reason_field()
            with t.div(classes="actions"):
                t.button("キャンセル", type="button", on_click=cancel, classes=button_classes("view"))
                t.button("停止する", type="submit", classes=button_classes("danger"))


def detail_sections(asset: dict[str, Any]) -> None:
    """権限と現在の商品の情報に合わせて、開ける項目に直接移動する。"""
    sections = [("api-operations", "API操作")]
    if product_views.has_usage_conditions(asset):
        sections.append(("api-conditions", "利用条件"))
    if asset.get("releases"):
        sections.append(("api-releases", "変更履歴"))
    if asset["owner"] in ctx["me"]["owners"]:
        sections += [("api-visibility", "公開範囲"), ("api-permissions", "操作権限")]
    if ctx["me"]["admin"]:
        sections.append(("api-control", "アクセス制御"))
    if len(sections) == 1:
        return

    def jump(event: Any) -> None:
        selected = str(event.currentTarget.value)
        target = document.getElementById(selected)
        for key, _ in sections:
            document.getElementById("jump-" + key).ariaPressed = str(key == selected).lower()
        if target.tagName == "DETAILS":
            target.open = True
            target = target.querySelector("summary")
        options = window.Object.new()
        options.preventScroll = True
        target.focus(options)
        options.block = "start"
        options.behavior = "instant"
        target.scrollIntoView(options)

    with t.div(classes="work-tabs detail-sections", role="group", aria_label="商品の情報"):
        for key, label in sections:
            t.button(
                label,
                classes=button_classes("view"),
                type="button",
                id="jump-" + key,
                value=key,
                aria_controls=key,
                aria_pressed=str(key == sections[0][0]).lower(),
                on_click=jump,
            )


def detail_body(a: dict[str, Any]) -> None:
    """選択中の商品に対する既存の操作と詳細を表示する。"""
    detail_sections(a)
    asset_description(a["summary"])
    with t.div(classes="product-meta"):
        if a.get("tags"):
            t.p("タグ　" + "、".join(a["tags"]))
        t.p(a["owner"] + " · " + ("公開中" if a["published"] else "未掲載"), classes="muted")
        t.p("公開責任者　" + (a.get("responsible_label") or a.get("responsible") or a["owner"]))
    if ctx["me"]["admin"]:
        with t.div(id="api-control", tabindex="-1", classes="api-control"):
            with operation_area("呼び出しの停止・再開"):
                t.p("状態：" + ("一時停止中" if a["suspended"] else "稼働中"))
                t.p("対象：このAPIの版を呼び出す、全環境のすべての利用者")
                t.p("停止中は、有効な利用権があっても呼び出せません。")
                t.p("掲載状態や個別の利用権は変更せず、通知も送信しません。")
                stop_reason_reference("asset", a["id"])
                if a["suspended"]:
                    btn("APIへのアクセスを再開", change_suspension, a, intent="execute")
                    t.p("周知は停止とは別の操作です。送信する場合は通知画面で宛先を確認してください。")
                    link("通知画面を開く", "notifications", button=True)
                else:
                    api_stop_dialog(a)
    if a.get("publication_stage"):
        t.p(product_views.publication_status(a))
    if a.get("can_review_publication") and not str(ctx.get("api_list_origin", "")).startswith("tasks/"):
        t.p(a.get("publication_guidelines", ""), classes="terms-text")
        product_views.review_node_field(a, True)
        field(
            "公開判断の理由",
            "publication-reason",
            required=input_rule("publication-reason"),
        )
        btn("公開申請を承認", review_publication, a, True, intent="execute")
        with operation_area("公開申請の却下"):
            btn("公開申請を却下", review_publication, a, False, intent="danger")
    if a.get("version_root"):
        t.p("版を指定する呼び出し識別子　" + a["version_root"] + "~" + (a.get("slug") or a["id"]))
    for environment, retirement in a.get("retirements", {}).items():
        with t.section(classes="box"):
            t.h2(LABEL.get(environment, environment) + "の提供終了予定")
            t.p("旧版の終了日時　" + retirement["ends_at"])
            link("移行先の版を開く", "api/" + retirement["successor"])
    if a["owner"] in ctx["me"]["owners"]:
        if a["published"]:
            link("同じ商品の新版を登録", "register?version_of=" + a["id"])
        if a.get("version_root"):
            link("旧版の提供終了を予約", "version-retirement/" + a["id"])
        if a.get("provider_version_status"):
            with t.section(classes="box", aria_label="版・環境別の提供状況"):
                t.h2("版・環境別の提供状況")
                version_status_lines(a["provider_version_status"])
        version_compare(a)
        product_views.publication_progress(a)
        publication_actions(a)
        policy_form(
            a,
            ctx["policy"],
            ctx["policy_directory"]["units"],
            fields=ctx["policy_directory"].get("metadata_fields", []),
        )
        product_views.saved_environment_settings(a, ctx["policy"], ctx["policy_directory"]["units"])
        operation_views.provider_view(a, ctx, field, btn, load)
        limits_form(a)
    docs_actions(a, ctx["me"], ctx.get("rights", []))
    for row in ctx.get("rights", []):
        with t.div(classes="grant-status"):
            if row.get("subject"):
                t.small("個人の利用権")
            t.strong(
                row["project"] + " · " + LABEL[row["environment"]] + " · " + LABEL[row["status"]],
                classes="pill " + row["status"],
            )
            if row.get("decision_reason"):
                t.span("判断理由　" + row["decision_reason"])
    product_views.usage_conditions(a)
    product_views.release_history(a)
    api_docs.view(
        a,
        ctx.get("rights", []),
        ctx.get("keys", []),
        subject=ctx["me"]["subject"],
        personal_project=ctx["me"]["personal_project"],
    )
