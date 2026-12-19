"""商品の利用条件と公開履歴を表示する。"""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

from apis import client
from content.button_style import button_classes
from content.input_rules import input_rule
from js import document
from puepy import t
from runtime.portal_ui import ctx

from components.controls import field
from components.review_flow import STATUS, flow_editor, flow_preview, read_flow

ENV = {"sandbox": "基本版（検証）", "staging": "準本番", "production": "本番"}
PUBLIC_URL = ":public-url"
ROUTES = {
    "provider": "提供者が承認",
    "department_provider": "所属部署が承認 → 提供者が承認",
    "department": "所属部署が承認",
    "auto": "申請条件を満たせば自動承認",
    "flow": "図で承認フローを組む",
    "custom": "承認者と順番を指定",
    "legacy": "商品共通の承認ルールを使用",
}


def field_row(spec: dict[str, Any]) -> None:
    """利用申請項目の編集行を表示する。"""
    with t.div(classes="application-field"):
        with t.label(classes="field"):
            t.span("申請項目名")
            t.input(
                classes="form-control field-name",
                value=spec.get("label", ""),
                placeholder="テスト実施ID",
                required=input_rule("application-field-name"),
            )
        with t.label(classes="scope-choice"):
            t.input(
                type="checkbox",
                classes="field-required",
                checked=spec.get("required", True),
                required=input_rule("application-required-toggle"),
            )
            t.span("入力必須")
        with t.label(classes="field"):
            t.span("受理する値（任意・1行に1件）")
            t.textarea(
                "\n".join(spec.get("allowed_values", [])),
                classes="form-control field-values",
                required=input_rule("application-values"),
            )
        t.button("項目を削除", type="button", classes=button_classes("view"), data_remove="yes")


def step_label(step: str) -> str:
    """承認ステップの表示名を返す。"""
    return dict(approval_options()).get(step, step)


def stage_is_actionable(stage: dict[str, Any], viewer: str) -> bool:
    """未割当か自分の担当の段階だけを操作対象にする。"""
    assignee = stage.get("subject")
    return assignee is None or isinstance(assignee, str) and bool(viewer) and assignee == viewer


def review_node_field(row: dict[str, Any], publication: bool) -> None:
    """画面内で対象の申請と担当段階を一意に選べるようにする。"""
    if row.get("reviewable"):
        nodes = row["publication_nodes"] if publication else row["application"]["flow"]
        field(
            "判断する段階",
            ("publication-node-" if publication else "node-") + row["id"],
            options=[
                (str(i), f"{i + 1}. " + step_label(nodes[i]["reviewer"])) for i in row["reviewable"]
            ],
            rule="review-node",
        )


def publication_status(asset: dict[str, Any]) -> str:
    """提供一覧と商品詳細に表示する公開状態を返す。"""
    if nodes := asset.get("publication_nodes"):
        return "公開承認待ち　" + "・".join(
            step_label(n["reviewer"]) for n in nodes if n["state"] == "ready"
        )
    if stage := asset.get("publication_stage"):
        position, total = asset.get("publication_position"), asset.get("publication_total")
        progress = f"（{position}/{total}段階）" if position and total else ""
        return "公開承認待ち" + progress + "　" + step_label(stage)
    return "公開中" if asset["published"] else "未掲載"


def publication_progress(asset: dict[str, Any]) -> None:
    """提供者に現在の申請の承認順、または次回申請の予定を示す。"""
    if asset["published"]:
        return
    if nodes := asset.get("publication_nodes"):
        t.h2("公開申請の進捗")
        with t.ol():
            for n in nodes:
                t.li(step_label(n["reviewer"]) + "（" + STATUS[n["state"]] + "）")
        return
    steps = asset.get("publication_steps", [])
    position = asset.get("publication_position")
    if asset.get("publication_stage"):
        if not steps or not position:
            return
        t.h2("公開申請の進捗")
        with t.ol():
            for index, step in enumerate(steps, 1):
                label = step_label(step)
                if index == position:
                    with t.li(aria_current="step"):
                        t.strong(label + "（承認待ち）")
                else:
                    t.li(label + ("（承認済み）" if index < position else "（未到達）"))
        return
    outcome = asset.get("publication_outcome")
    if outcome == "rejected":
        t.p("公開申請は却下されました。理由：" + asset.get("publication_reason", ""))
    elif outcome == "withdrawn":
        t.p("公開申請を取り下げました。")
    if steps:
        t.p(
            "次回の公開申請（全"
            + str(len(steps))
            + "段階）　"
            + " → ".join(step_label(s) for s in steps)
        )
    elif next_flow := asset.get("publication_next_flow"):
        t.h2("次回の公開申請の承認経路")
        flow_preview(next_flow, dict(approval_options()))


def approval_options() -> list[tuple[str, str]]:
    """指定可能な組織と利用者を名前付きの選択肢にする。"""
    directory = ctx.get("policy_directory", {})
    return [
        ("admin", "管理者"),
        ("project_leader", "提供プロジェクトのリーダー"),
        ("provider", "提供プロジェクトのメンバー"),
        ("department", "申請者の所属部署の上長"),
        *[
            ("member/" + u["id"], u["name"] + "のメンバー（誰か1人）")
            for u in directory.get("units", [])
            if u["kind"] == "project"
        ],
        *[
            ("unit/" + u["id"], u["name"] + "のリーダー")
            for u in directory.get("units", [])
            if u["kind"] in ("project", "department")
        ],
        *[
            (
                "person/" + u["subject"],
                (u.get("full_name") or u["username"]) + "（" + u["username"] + "）",
            )
            for u in directory.get("users", [])
        ],
    ]


def step_row(step: str, units: list[dict[str, Any]]) -> None:
    """承認ステップの編集行を表示する。"""
    with t.div(classes="approval-step"):
        with t.label(classes="field"):
            t.span("承認先")
            with t.select(classes="form-select", required=input_rule("approval-target")):
                choices = dict(approval_options())
                choices.update(
                    {
                        ("unit/" + u["id"]): u["name"] + "のリーダー"
                        for u in units
                        if u["kind"] in ("project", "department")
                    }
                )
                if step:
                    choices.setdefault(step, step)
                for key, title in choices.items():
                    t.option(title, value=key, selected=key == step)
                t.option("ユーザー名で指名", value="person/")
                t.option("組織IDでリーダーを指定", value="unit/")
        with t.label(classes="field step-identifier"):
            t.span("承認先のユーザー名または組織ID")
            t.input(
                classes="form-control",
                type="text",
                required=input_rule("approval-identifier", step in ("person/", "unit/")),
            )
        t.button("段階を削除", type="button", classes=button_classes("view"), data_remove="step")


def change_step_target(event: Any) -> None:
    """複製された承認行でも、個別の宛先を選んだときだけ識別子を必須にする。"""
    target = event.target
    if str(target.tagName).lower() == "select" and (row := target.closest(".approval-step")):
        row.querySelector("input").required = input_rule(
            "approval-identifier", str(target.value) in ("person/", "unit/")
        )


def selected_step(element: Any) -> str:
    """選択した承認先または入力した個別の宛先を読み取る。"""
    key = str(element.value)
    if key in ("person/", "unit/"):
        identifier = str(element.closest(".approval-step").querySelector("input").value).strip()
        if not identifier:
            raise client.InputError("承認先のユーザー名または組織IDを入力してください")
        return key + identifier
    return key


def serial_flow(steps: list[str]) -> list[dict[str, Any]]:
    """既存の承認順を一段ずつ接続したフローに変換する。"""
    return [{"reviewer": step, "after": [i - 1] if i else []} for i, step in enumerate(steps)]


def offer_editor(
    env: str,
    rule: dict[str, Any],
    field: Callable[..., None],
    existing: bool,
    units: list[dict[str, Any]],
) -> None:
    """環境別の利用条件編集欄を描画する。"""
    prefix = "offer-" + env
    with t.details(classes="offer-editor"):
        t.summary(ENV[env] + "の利用・承認条件")
        field(
            "利用の説明",
            prefix + "-instructions",
            textarea=True,
            text=rule.get("instructions", ""),
            rule="offer-instructions",
        )
        field(
            "同意を必須にする利用規約",
            prefix + "-terms",
            textarea=True,
            text=rule.get("terms", ""),
            rule="offer-terms",
        )

        def switch_flow(event: Any) -> None:
            document.getElementById(prefix + "-visual").hidden = str(event.target.value) != "flow"

        field(
            "承認フロー",
            prefix + "-route",
            options=list(ROUTES.items()),
            on_change=switch_flow,
            text=rule.get("route", "legacy" if existing or env != "production" else "provider"),
            rule="offer-route",
        )

        with t.div(id=prefix + "-visual", hidden=rule.get("route") != "flow"):
            flow_editor(
                prefix,
                rule.get("flow") or serial_flow(rule.get("steps") or ["provider"]),
                approval_options(),
            )

        def manage(event: Any) -> None:
            target = event.target
            if target.getAttribute("data-add") == "step":
                template = document.getElementById(prefix + "-step-template").firstElementChild
                document.getElementById(prefix + "-steps").appendChild(template.cloneNode(True))
            elif target.getAttribute("data-remove") == "step":
                target.closest(".approval-step").remove()
            elif target.getAttribute("data-remove") == "yes":
                target.closest(".application-field").remove()
            elif target.getAttribute("data-add") == "yes":
                template = document.getElementById(prefix + "-template").firstElementChild
                document.getElementById(prefix + "-fields").appendChild(template.cloneNode(True))

        with t.div(on_click=manage, on_change=change_step_target):
            with t.details(open=rule.get("route") == "custom"):
                t.summary("カスタム承認の順番")
                t.p("「承認者と順番を指定」を選び、承認先を順に追加してください。")
                with t.div(id=prefix + "-steps"):
                    for step in rule.get("steps", []):
                        step_row(step, units)
                with t.div(id=prefix + "-step-template", hidden=True):
                    step_row("provider", units)
                t.button(
                    "承認段階を追加", type="button", classes=button_classes("view"), data_add="step"
                )
            with t.div(id=prefix + "-fields"):
                for spec in rule.get("fields", []):
                    field_row(spec)
            with t.div(id=prefix + "-template", hidden=True):
                field_row({})
            t.button("申請項目を追加", type="button", classes=button_classes("view"), data_add="yes")


def read_offer(env: str, value: Callable[[str], str]) -> dict[str, Any]:
    """編集欄から利用条件を読み取る。"""
    prefix = "offer-" + env
    fields = []
    rows = document.getElementById(prefix + "-fields").children
    for i in range(rows.length):
        row = rows.item(i)
        label = str(row.querySelector(".field-name").value).strip()
        if not label:
            raise client.InputError(ENV[env] + "の申請項目名を入力してください")
        fields.append(
            {
                "label": label,
                "required": bool(row.querySelector(".field-required").checked),
                "allowed_values": [
                    v.strip()
                    for v in str(row.querySelector(".field-values").value).splitlines()
                    if v.strip()
                ],
            }
        )
    steps = document.getElementById(prefix + "-steps").querySelectorAll("select")
    return {
        "steps": [selected_step(steps.item(i)) for i in range(steps.length)]
        if value(prefix + "-route") == "custom"
        else [],
        **({"flow": read_flow(prefix)} if value(prefix + "-route") == "flow" else {}),
        "instructions": value(prefix + "-instructions"),
        "terms": value(prefix + "-terms"),
        "route": value(prefix + "-route"),
        "fields": fields,
    }


def requirements(asset: dict[str, Any], env: str, field: Callable[..., None], first: bool) -> None:
    """環境別の利用条件と規約を表示する。"""
    rule = asset.get("offers", {}).get(env, {})
    with t.div(id="requirements-" + env, hidden=not first):
        t.p("承認フロー　" + ROUTES[rule.get("route", "legacy")])
        if rule.get("flow"):
            flow_preview(rule["flow"], dict(approval_options()))
        if rule.get("steps"):
            t.p(" → ".join(step_label(s) for s in rule["steps"]))
        if rule.get("instructions"):
            t.p(rule["instructions"], classes="terms-text")
        if rule.get("terms"):
            t.h3("利用規約")
            t.p(rule["terms"], classes="terms-text")
            with t.label(classes="scope-choice"):
                t.input(id="agree-" + env, type="checkbox", required=input_rule("terms-consent"))
                t.span(ENV[env] + "の利用規約に同意する（必須）")
        for i, item in enumerate(rule.get("fields", [])):
            field(
                item["label"],
                f"answer-{env}-{i}",
                required=input_rule("application-answer", bool(item["required"])),
            )


def usage_conditions(asset: dict[str, Any]) -> None:
    """申請に進む前に、公開中の商品の提供環境ごとの条件を読み取れるようにする。"""
    environments = asset["environments"]
    offers = asset.get("offers", {})
    if not asset["published"] or not any(env in offers for env in environments):
        return
    with t.details(classes="box usage-conditions"):
        t.summary("環境別の利用条件")
        for env in environments:
            label = ENV[env]
            rule = offers.get(env, {})
            with t.section(aria_label=label):
                t.h3(label)
                route = rule.get("route", "legacy")
                route_label = {
                    "flow": "申請条件に応じた承認経路で審査",
                    "custom": "指定された順番で審査",
                }.get(route, ROUTES.get(route))
                if route_label:
                    t.p("承認フロー　" + route_label)
                if instructions := rule.get("instructions"):
                    t.p(instructions, classes="terms-text")
                if terms := rule.get("terms"):
                    t.h4("利用規約")
                    t.p(terms, classes="terms-text")
                if fields := rule.get("fields"):
                    t.h4("申請時に入力する項目")
                    with t.ul():
                        for item in fields:
                            t.li(item["label"] + ("（必須）" if item["required"] else "（任意）"))


def application_form(asset: dict[str, Any], field: Callable[..., None], environment: str = "") -> None:
    """利用申請の入力欄を組み立てる。"""
    envs = asset["environments"]
    selected = environment if environment in envs else next(iter(envs), "")

    def select_env(event: Any) -> None:
        selected = str(event.target.value)
        for env in envs:
            document.getElementById("requirements-" + env).hidden = env != selected

    with t.label(classes="field"):
        t.span("環境（必須）")
        with t.select(
            id="environment",
            classes="form-select",
            required=input_rule("environment"),
            on_change=select_env,
        ):
            for env in envs:
                t.option(ENV[env], value=env, selected=env == selected)
    for env in envs:
        requirements(asset, env, field, env == selected)


def answers(asset: dict[str, Any], env: str, value: Callable[[str], str]) -> dict[str, Any]:
    """入力された回答・規約同意・版を読み取る。"""
    rule = asset.get("offers", {}).get(env, {})
    data = {}
    for i, item in enumerate(rule.get("fields", [])):
        name = f"answer-{env}-{i}"
        answer = value(name)
        if item["required"] and not answer:
            raise client.FieldError({name: item["label"] + "を入力してください"})
        if answer:
            data[item["label"]] = answer
    consent = "agree-" + env
    accepted = bool(rule.get("terms") and document.getElementById(consent).checked)
    if rule.get("terms") and not accepted:
        raise client.FieldError({consent: "利用規約への同意が必要です"})
    return {"answers": data, "terms_accepted": accepted, "offer_version": rule.get("version", "")}


def release_history(asset: dict[str, Any]) -> None:
    """公開版ごとの変更内容を表で表示する。"""
    if not asset.get("releases"):
        return
    with t.details(classes="box release-history"):
        with t.summary():
            t.span("公開版の変更履歴", id="release-history-heading")
        with (
            t.div(
                classes="table-scroll release-table",
                role="region",
                aria_labelledby="release-history-heading",
                tabindex="0",
            ),
            t.table(aria_labelledby="release-history-heading"),
        ):
            with t.thead(), t.tr():
                for label in (
                    "公開版",
                    "公開日",
                    "APIバージョン",
                    "OpenAPI",
                    "変更内容",
                    "提供者の説明",
                ):
                    t.th(label, scope="col")
            with t.tbody():
                for row in asset["releases"]:
                    with t.tr():
                        t.th(f"第{row['number']}版", scope="row")
                        published = row["published_at"][:10]
                        with t.td():
                            t.time(published, datetime=published)
                        t.td(row["api_version"])
                        t.td(row["openapi"])
                        changes = [
                            (title, row[key])
                            for key, title in (
                                ("added", "追加"),
                                ("changed", "変更"),
                                ("removed", "削除"),
                            )
                            if row[key]
                        ]
                        with t.td():
                            if changes:
                                with t.dl():
                                    for title, items in changes:
                                        t.dt(title)
                                        with t.dd(), t.ul():
                                            for item in items:
                                                t.li(item)
                            else:
                                t.span("—")
                        t.td(row["note"] or "—", classes="terms-text")
