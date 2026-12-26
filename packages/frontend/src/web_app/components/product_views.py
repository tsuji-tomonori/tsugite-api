"""商品の利用条件と公開履歴を表示する。"""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

from apis import access as access_api
from apis import client
from content.button_style import button_classes
from content.input_rules import input_rule
from js import document
from puepy import t
from runtime.portal_ui import ctx, value

from components.controls import btn, field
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


def manual_route_label(rule: dict[str, Any]) -> str:
    """条件に一致しない申請に使う既存の手動審査順を説明する。"""
    route = rule.get("route", "legacy")
    if route in ("custom", "flow"):
        return ROUTES[route]
    return ROUTES["provider"] if route in ("auto", "legacy") else ROUTES[route]


def effective_project_lifetime(
    data: dict[str, Any], asset_id: str, value: str
) -> tuple[int, int] | None:
    """既存の発行条件に含まれる同一商品の値だけから、未保存の環境上限の最小値を求める。"""
    affiliation = min([60, *(row["minutes"] for row in data["limits"])])
    shared = next((row["max_minutes"] for row in data["assets"] if row["id"] == asset_id), None)
    if not asset_id:
        shared = affiliation
    if shared is None:
        return None
    return affiliation, min(shared, int(value)) if value else shared


def project_lifetime_preview(
    prefix: str, asset_id: str, units: list[dict[str, Any]], projects: list[str]
) -> None:
    """自分の所属で取得できた実際の上限だけを使い、現在の入力で適用する値を試算する。"""
    if not projects:
        return
    names = {row["id"]: row["name"] for row in units if row["id"] in projects}
    choice = prefix + "-preview-project"
    output = prefix + "-preview-lifetime"
    cap_id = prefix + "-token-lifetime"

    async def preview() -> None:
        panel = document.getElementById(output)
        project, current = value(choice), value(cap_id)
        ctx["keep_form"] = True
        if project not in projects:
            panel.textContent = "上限を確認する自身のプロジェクトを選んでください。"
            return
        panel.textContent = "上限を確認しています。"
        data = await access_api.options(project)
        if not panel.isConnected or (value(choice), value(cap_id)) != (project, current):
            if panel.isConnected:
                panel.textContent = "設定を変更したので、もう一度確認してください。"
            return
        result = effective_project_lifetime(data, asset_id, current)
        if result is None:
            panel.textContent = "この商品について、選んだ所属先の上限は未確認です。"
            return
        affiliation, applied = result
        label = "適用する上限" if asset_id else "登録前の上限の試算"
        panel.textContent = f"所属先の上限：{affiliation}分。{label}：{applied}分。"

    def invalidate(_event: Any) -> None:
        document.getElementById(output).textContent = ""

    field(
        "上限を確認する自身のプロジェクト",
        choice,
        options=[("", "選択してください"), *((p, names.get(p, p)) for p in sorted(projects))],
        rule="offer-preview-project",
        on_change=invalidate,
    )
    btn("適用する上限を確認", preview, intent="view")
    t.p(id=output, role="status")


def environment_settings(
    env: str,
    rule: dict[str, Any],
    units: list[dict[str, Any]],
    asset_id: str,
    projects: list[str],
    *,
    can_edit_lifetime: bool,
) -> None:
    """指定環境の部署条件とアクセストークン上限だけを入力する。"""
    prefix = "offer-" + env
    departments = [(row["id"], row["name"]) for row in units if row["kind"] == "department"]
    with t.fieldset(id=prefix + "-automatic", aria_label="属性で自動承認"):
        t.legend("属性で自動承認")
        field(
            "自動承認する申請者の部署",
            prefix + "-auto-department",
            options=[("", "部署条件なし（承認フローに従う）"), *departments],
            text=rule.get("auto_department") or "",
            rule="offer-auto-department",
        )
        t.p("指定した部署の直接所属なら自動承認し、不一致の申請は設定済みの手動審査に回します。")
        t.p("規約への同意と必須の回答は、自動承認の場合も必要です。")

    def clear_lifetime_preview(_event: Any) -> None:
        if panel := document.getElementById(prefix + "-preview-lifetime"):
            panel.textContent = ""

    with t.fieldset(id=prefix + "-lifetime", aria_label="トークンの有効期間"):
        t.legend("トークンの有効期間")
        field(
            "この環境のトークン上限",
            prefix + "-token-lifetime",
            options=[
                ("", "環境の上限なし（共通設定を使用）"),
                *((str(n), f"{n}分") for n in range(1, 61)),
            ],
            text=str(rule.get("token_lifetime_minutes") or ""),
            rule="inherited-token-limit",
            on_change=clear_lifetime_preview,
            disabled=not can_edit_lifetime,
        )
        t.p("商品共通・所属先・対象環境で設定されたうち、最も短い上限を適用します。")
        t.p("短縮した上限は、発行済みのトークンの次回呼び出しにも適用されます。")
        if can_edit_lifetime:
            project_lifetime_preview(prefix, asset_id, units, projects)
        else:
            t.small("環境の上限は互換版の確認後に変更できます。保存済みの上限は適用されます。")


def offer_editor(
    env: str,
    rule: dict[str, Any],
    field: Callable[..., None],
    existing: bool,
    units: list[dict[str, Any]],
    *,
    asset_id: str = "",
    projects: list[str] | None = None,
    can_edit_lifetime: bool = False,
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

        environment_settings(
            env, rule, units, asset_id, projects or [], can_edit_lifetime=can_edit_lifetime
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
    cap = value(prefix + "-token-lifetime")
    return {
        "auto_department": value(prefix + "-auto-department") or None,
        "token_lifetime_minutes": int(cap) if cap else None,
        "steps": [selected_step(steps.item(i)) for i in range(steps.length)]
        if value(prefix + "-route") == "custom"
        else [],
        **({"flow": read_flow(prefix)} if value(prefix + "-route") == "flow" else {}),
        "instructions": value(prefix + "-instructions"),
        "terms": value(prefix + "-terms"),
        "route": value(prefix + "-route"),
        "fields": fields,
    }


def saved_environment_settings(
    asset: dict[str, Any], policy: dict[str, Any], units: list[dict[str, Any]]
) -> None:
    """提供元に保存済みの設定を環境ごとに読み取り専用で示す。"""
    offers = asset.get("offers", {})
    visible = [
        env
        for env in asset["environments"]
        if offers.get(env, {}).get("auto_department")
        or offers.get(env, {}).get("token_lifetime_minutes")
    ]
    if not visible:
        return
    names = {row["id"]: row["name"] for row in units}
    with t.details(classes="box", id="saved-environment-settings"):
        t.summary("保存済みの環境別利用設定")
        t.p("公開範囲は商品共通です。")
        for env in visible:
            item = offers[env]
            with t.section(aria_label=ENV[env] + "の保存済み利用設定"):
                t.h3(ENV[env] + "の利用設定（保存済み）")
                audience = [
                    names.get(unit, "未確認")
                    for key in ("departments", "projects", "metadata_values")
                    for unit in policy.get(key, [])
                ]
                t.p(
                    "公開範囲："
                    + (
                        "全員"
                        if policy.get("visibility") == "all"
                        else "・".join(audience) or "限定公開"
                    )
                )
                t.p("規約への同意：" + ("必須" if item.get("terms") else "規約なし"))
                if department := item.get("auto_department"):
                    t.p("自動承認：" + names.get(department, "部署名は未確認") + "に所属")
                t.p("手動審査：" + manual_route_label(item))
                if cap := item.get("token_lifetime_minutes"):
                    t.p(f"この環境の有効期間上限：{cap}分")


def requirements(asset: dict[str, Any], env: str, field: Callable[..., None], first: bool) -> None:
    """環境別の利用条件と規約を表示する。"""
    rule = asset.get("offers", {}).get(env, {})
    with t.div(id="requirements-" + env, hidden=not first):
        if rule.get("conditional_approval"):
            t.p("部署条件に一致しない申請は手動で審査します。")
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


def has_usage_conditions(asset: dict[str, Any]) -> bool:
    """公開中の提供環境に一つでも利用条件があれば、詳細とその入口を表示する。"""
    return bool(asset["published"]) and any(
        env in asset.get("offers", {}) for env in asset["environments"]
    )


def usage_conditions(asset: dict[str, Any]) -> None:
    """申請に進む前に、公開中の商品の提供環境ごとの条件を読み取れるようにする。"""
    if not has_usage_conditions(asset):
        return
    environments = asset["environments"]
    offers = asset.get("offers", {})
    with t.details(classes="box usage-conditions", id="api-conditions"):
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


def scroll_release_history(event: Any) -> None:
    """横長の履歴表にフォーカスがあるときだけ、HomeとEndで表の両端へ移動する。"""
    region = event.currentTarget
    if (
        event.key not in ("Home", "End")
        or event.target != region
        or event.ctrlKey
        or event.altKey
        or event.metaKey
        or event.shiftKey
        or region.scrollWidth <= region.clientWidth
    ):
        return
    event.preventDefault()
    region.scrollLeft = region.scrollWidth if event.key == "End" else 0


def release_history(asset: dict[str, Any]) -> None:
    """公開版ごとの変更内容を表で表示する。"""
    if not asset.get("releases"):
        return
    with t.details(classes="box release-history", id="api-releases"):
        with t.summary():
            t.span("公開版の変更履歴", id="release-history-heading")
        with (
            t.div(
                classes="table-scroll release-table",
                role="region",
                aria_labelledby="release-history-heading",
                tabindex="0",
                on_keydown=scroll_release_history,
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
