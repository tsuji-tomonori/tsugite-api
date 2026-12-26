"""認証情報の発行・更新フォームを表示する。"""

from __future__ import annotations

import json
from collections.abc import Awaitable, Callable, Sequence
from datetime import UTC, datetime
from typing import Any
from urllib.parse import quote

from apis import access as access_api
from apis import client
from content.access_log_display import local_time
from content.input_rules import input_rule
from js import document, window
from puepy import t

from components.controls import link
from components.credential_scope import (
    ENVIRONMENT_LABELS,
    checkbox,
    choose,
    operation_fields,
    scope_fields,
)
from components.list_layout import result_table
from components.member_identity import person_label
from components.work_tabs import choice_tabs
from components.workspace_views import ancestors

MODES = {
    "bearer": "短期Bearer",
    "app": "アプリ（ユーザー委任）",
    "system": "システム（無人実行）",
}


def val(identifier: str) -> str:
    """入力値の前後の空白を除く。"""
    return str(document.getElementById(identifier).value).strip()


def number(
    label: str,
    identifier: str,
    initial: Any,
    low: int,
    high: int,
    placeholder: str = "",
    on_change: Callable[[Any], None] | None = None,
    *,
    required: bool | None = None,
) -> None:
    """範囲付きの数値入力欄を描画する。"""
    attrs = {"on_change": on_change} if on_change else {}
    with t.label(classes="field"):
        t.span(label, id=identifier + "-label")
        t.input(
            id=identifier,
            classes="form-control",
            type="number",
            min=low,
            max=high,
            step=1,
            value=str(initial),
            placeholder=placeholder,
            aria_labelledby=identifier + "-label",
            **attrs,
            required=required,
        )


def minutes(identifier: str, label: str, low: int, high: int) -> int:
    """指定範囲内の分数を読み取る。"""
    try:
        value = int(val(identifier))
    except ValueError:
        raise client.InputError(label + "は分単位の整数で指定してください") from None
    if not low <= value <= high:
        raise client.InputError(f"{label}は{low}～{high}分で選んでください")
    return value


def draw_timeline(ttl: int, refresh: int) -> None:
    """発行、更新開始、設定した期限を同じ時間軸に表示する。"""
    with t.section(classes="token-timeline", aria_labelledby="cred-timeline-title"):
        t.h3("トークンの時間軸", id="cred-timeline-title")
        with t.div(role="status", aria_atomic="true"):
            t.p(id="cred-timeline-hint")
            with t.div(id="cred-timeline-steps"):
                t.progress(id="cred-timeline-track", value=refresh, max=ttl, aria_hidden="true")
                with t.ol(role="list"):
                    t.li("発行直後")
                    t.li(t.strong(f"{refresh}分後", id="cred-timeline-refresh"), "：更新できる")
                    t.li(t.strong(f"{ttl}分後", id="cred-timeline-expiry"), "：このトークンの期限")
        t.p(
            "更新開始は自動更新ではありません。指定時間を過ぎて次に取得すると、新しいトークンが発行されます。",
            classes="muted",
        )
        t.p(
            "この時間軸は入力したトークンの期限を示します。APIキー自体の失効とは別です。",
            classes="muted",
        )


def update_timeline(maximum: int | None) -> None:
    """入力値を変えず、画面上の見積もりだけを更新する。"""
    steps = document.getElementById("cred-timeline-steps")
    hint = document.getElementById("cred-timeline-hint")
    if maximum is None:
        steps.hidden = True
        hint.textContent = "承認済みの環境を選ぶと時間軸を表示します。"
        return
    try:
        ttl = minutes("cred-ttl", "有効期限", 1, maximum)
        refresh = minutes("cred-refresh", "更新開始", 1, ttl)
    except client.InputError as error:
        steps.hidden = True
        hint.textContent = f"{error}。範囲内の値を入力すると時間軸を表示します。"
        return
    track = document.getElementById("cred-timeline-track")
    track.max, track.value = ttl, refresh
    document.getElementById("cred-timeline-refresh").textContent = f"{refresh}分後"
    document.getElementById("cred-timeline-expiry").textContent = f"{ttl}分後"
    hint.textContent = ""
    steps.hidden = False


def limit_view(
    ctx: dict[str, Any],
    field: Callable[..., None],
    btn: Callable[..., object],
    reload: Callable[[], Awaitable[None]],
    *,
    kind: str,
    identifier: str,
) -> None:
    """有効期限の上限を表示して編集する。"""
    me = ctx["me"]["subject"]
    endpoint = "/credential-limits/" + kind + "/" + quote(identifier, safe="")
    state = ctx.get("credential_limit", {})
    prefix = "token-limit-" + kind + "-" + identifier

    async def open_limit() -> None:
        data = await access_api.limits(endpoint)
        ctx["credential_limit"] = {"owner": me, "endpoint": endpoint, "data": data}

    async def save() -> None:
        value = val(prefix)
        max_minutes = (
            minutes(prefix, "有効期限の上限", 1, decision["inherited_minutes"]) if value else None
        )
        await access_api.save_limits(endpoint, {"max_minutes": max_minutes})
        await open_limit()
        await reload()
        ctx["message"] = "有効期限の上限を保存しました"

    async def close() -> None:
        ctx.pop("credential_limit", None)

    if state.get("endpoint") != endpoint or state.get("owner") != me:
        btn("アクセストークンの上限を設定", open_limit, intent="view")
        return
    decision = state["data"]
    upper = decision["inherited_minutes"]
    t.h3("アクセストークンの有効期限")
    t.p(f"上位設定の上限　{upper}分")
    t.p("実際に適用する上限は、対象APIと利用者の所属先に設定された上限のうち最も短い値です。")
    t.p(
        "上限を短縮すると、発行済みのトークンにも次のAPI呼び出しから適用します。"
        "発行から新しい上限以上の時間が経ったトークンでは呼び出せません。"
    )
    number(
        "この範囲の上限（分）",
        prefix,
        decision.get("max_minutes") or "",
        1,
        upper,
        "空欄で上位設定を継承",
        required=input_rule("inherited-token-limit"),
    )
    with t.div(classes="btn-grouping"):
        btn("有効期限の上限を保存", save, intent="execute")
        btn("設定を閉じる", close, intent="view")


def checked(identifier: str) -> bool:
    """チェック状態を読み取る。"""
    return bool(document.getElementById(identifier).checked)


def render_form(
    ctx: dict[str, Any],
    project: str,
    options: dict[str, Any],
    field: Callable[..., None],
    btn: Callable[..., object],
    reload: Callable[[], Awaitable[None]],
    *,
    project_picker: Callable[[], None] | None = None,
    project_list: Callable[[], None] | None = None,
    initial_mode: str = "bearer",
) -> None:
    """発行条件のフォームを表示する。"""
    assets = options["assets"]
    members = options["members"]
    cap = int(options["max_minutes"])
    personal = project == ctx["me"].get("personal_project")
    modes = dict(MODES)
    if personal or not options["may_manage"]:
        modes.pop("system")

    if initial_mode not in modes:
        initial_mode = "bearer"
    scoped = ctx["me"].get("scoped_write_available") is True
    initial_kind = "shared" if initial_mode == "system" else "personal"

    def target_kind() -> str:
        return "shared" if val("cred-mode") == "system" else val("cred-kind")

    def selected_indexes() -> list[int]:
        if val("cred-scope") == "single":
            selection = val("cred-single-" + target_kind())
            return [int(selection.partition("/")[0])] if selection else []
        return [i for i in range(len(assets)) if checked(f"cred-api-{i}")]

    def selected_environment(kind: str, index: int) -> str:
        if val("cred-scope") == "single":
            return val("cred-single-" + kind).partition("/")[2]
        return val(f"cred-env-{kind}-{index}")

    def current_limit() -> int | None:
        scope = val("cred-scope")
        if scope == "all":
            return cap
        indexes = selected_indexes()
        if scope == "single" and not indexes:
            return cap
        if scope not in ("environment", "single"):
            return min((assets[i]["max_minutes"] for i in indexes), default=cap)
        kind = "shared" if val("cred-mode") == "system" else val("cred-kind")
        available = "shared_environments" if kind == "shared" else "approved_environments"
        limits = []
        for i in indexes:
            env = selected_environment(kind, i)
            limit = assets[i].get("environment_max_minutes", {}).get(env)
            if env not in assets[i].get(available, ()) or type(limit) is not int:
                return None
            limits.append(limit)
        return min(limits, default=None)

    def sync(event: Any) -> None:
        mode = val("cred-mode")
        scope = val("cred-scope")
        restricted = scope != "all"
        document.getElementById("cred-heading").textContent = titles[mode]
        for code in modes:
            document.getElementById("cred-note-" + code).hidden = code != mode
        kind = document.getElementById("cred-kind")
        if mode == "system":
            kind.value = "shared"
        elif kind.disabled and not personal:
            kind.value = "personal"
        kind.disabled = mode == "system" or personal
        indexes = set(selected_indexes())
        document.getElementById("cred-api-list").hidden = not restricted or (
            scope == "single" and not indexes
        )
        if scoped:
            for owner in ("personal", "shared"):
                document.getElementById("cred-quick-" + owner).hidden = (
                    scope != "single" or str(kind.value) != owner
                )
        for i in range(len(assets)):
            document.getElementById(f"cred-card-{i}").hidden = scope == "single" and i not in indexes
            document.getElementById(f"cred-pick-{i}").hidden = scope == "single"
            document.getElementById(f"cred-detail-{i}").hidden = i not in indexes
            for owner in ("personal", "shared"):
                document.getElementById(f"cred-status-{owner}-{i}").hidden = str(kind.value) != owner
                environment = document.getElementById(f"cred-env-{owner}-field-{i}")
                if environment:
                    environment.hidden = scope != "environment" or str(kind.value) != owner
            is_limited = val(f"cred-actions-{i}") == "selected"
            document.getElementById(f"cred-ops-{i}").hidden = not is_limited
        allow_people = mode == "app" and str(kind.value) == "shared"
        document.getElementById("cred-people").hidden = not allow_people
        document.getElementById("cred-user-list").hidden = val("cred-user-scope") != "selected"
        maximum = current_limit()
        document.getElementById("cred-ttl").max = "" if maximum is None else str(maximum)
        document.getElementById("cred-policy-cap").textContent = (
            "対象APIごとに承認済みの環境を選ぶと、有効期限の上限が表示されます。"
            if maximum is None
            else f"この範囲で選べる有効期限　最長{maximum}分"
        )
        update_timeline(maximum)

    async def issue() -> None:
        if val("credential-project") != project:
            raise client.InputError("変更先のプロジェクトで発行条件を確認してください")
        mode = val("cred-mode")
        kind = "shared" if mode == "system" else val("cred-kind")
        scope = val("cred-scope")
        selected = selected_indexes() if scope != "all" else []
        if not selected and scope != "all":
            raise client.InputError("対象APIを1件以上選んでください")
        environments = {}
        if scope in ("environment", "single"):
            if ctx["me"].get("scoped_write_available") is not True:
                raise client.InputError("環境を限定する新しい発行は互換版の確認後に利用できます")
            for i in selected:
                env = selected_environment(kind, i)
                available = "shared_environments" if kind == "shared" else "approved_environments"
                if env not in assets[i].get(available, ()):
                    raise client.InputError(assets[i]["name"] + "の承認済み環境を選んでください")
                environments[assets[i]["id"]] = env
        maximum = current_limit()
        if maximum is None:
            raise client.InputError("発行条件を再取得して、選んだ環境の有効期限を確認してください")
        ttl = minutes("cred-ttl", "有効期限", 1, maximum)
        refresh = minutes("cred-refresh", "更新開始", 1, ttl)
        operations = {}
        for i in selected:
            if val(f"cred-actions-{i}") == "selected":
                ids = [s for k, s in enumerate(assets[i]["operations"]) if checked(f"cred-op-{i}-{k}")]
                if not ids:
                    raise client.InputError(assets[i]["name"] + "の操作を1件以上選んでください")
                operations[assets[i]["id"]] = ids
        people = []
        if mode == "app" and kind == "shared" and val("cred-user-scope") == "selected":
            people = [r["subject"] for i, r in enumerate(members) if checked(f"cred-user-{i}")]
            if not people:
                raise client.InputError("利用者を1人以上選んでください")
        if not val("cred-name"):
            raise client.InputError("APIキーの名前を入力してください")
        issuer = ctx["me"]["subject"]
        result = await access_api.issue(
            {
                "name": val("cred-name"),
                "project": project,
                "kind": kind,
                "mode": mode,
                "ttl_minutes": ttl,
                "refresh_minutes": refresh,
                "api_ids": [assets[i]["id"] for i in selected],
                "operations": operations,
                "users": people,
                **({"environments": environments} if environments else {}),
            }
        )
        ctx.pop("credential_options", None)
        try:
            await reload()
        finally:
            if (ctx.get("me") or {}).get("subject") == issuer:
                remember(ctx, result, mode)
        ctx["message"] = "APIキーを発行しました"

    titles = {"bearer": "短期Bearer", "app": "アプリ認証", "system": "システム認証"}
    switch = choice_tabs(
        "cred-mode", "認証方式の切り替え", [(k, titles[k]) for k in modes], initial_mode, sync
    )
    choose(
        "認証方式",
        "cred-mode",
        modes.items(),
        switch,
        required=input_rule("cred-mode"),
        selected=initial_mode,
    )
    with t.div(classes="work-pair credential-pair"):
        if project_list and "system" in modes:
            project_list()
        with t.section(classes="work-panel credential-settings"):
            t.h2(titles[initial_mode], id="cred-heading", data_icon="key")
            field("APIキーの名前", "cred-name", placeholder="例　棚卸アプリ")
            if project_picker:
                project_picker()
            choose(
                "APIキーの所有者",
                "cred-kind",
                [("personal", "本人")]
                if personal
                else [("personal", "本人"), ("shared", "プロジェクト")],
                sync,
                required=input_rule("cred-kind"),
                selected=initial_kind,
                disabled=initial_mode == "system" or personal,
            )
            scope_fields(assets, initial_kind, scoped, sync)
            with t.div(id="cred-people", hidden=True):
                choose(
                    "アプリを利用できる人",
                    "cred-user-scope",
                    [("all", "対象プロジェクトの利用者"), ("selected", "利用者を指定")],
                    sync,
                    required=input_rule("cred-user-scope"),
                )
                with t.div(id="cred-user-list", hidden=True):
                    for i, r in enumerate(members):
                        checkbox(f"cred-user-{i}", person_label(r))
            notes = {
                "bearer": "発行したトークンをBearerとしてすぐに使えます。有効期間中は値を持つ人が呼び出せます。",
                "app": "アプリのクライアント認証情報と利用者のログイン情報で、本人に許可した操作のトークンを取得します。",
                "system": "クライアント認証情報は失効させるまで利用でき、無人ジョブが必要なときにアクセストークンを取得します。",
            }
            for code in modes:
                t.p(
                    notes[code], id="cred-note-" + code, classes="info-line", hidden=code != initial_mode
                )
            with t.div(classes="credential-actions"):
                if project_picker:
                    link("キャンセル", "keys", button=True)
                btn("APIキーを発行", issue, intent="execute")
        with t.div(classes="credential-right"):
            operation_fields(assets, initial_kind, scoped, sync)
            with t.section(classes="work-panel credential-lifetime"):
                t.h2("アクセストークン", data_icon="shield")
                maximum = cap
                t.p(f"この範囲で選べる有効期限　最長{maximum}分", id="cred-policy-cap")
                if options.get("limits"):
                    with t.details():
                        t.summary("有効期限を制限している設定")
                        for limit in options["limits"]:
                            t.p(f"{limit['name']}　{limit['minutes']}分")
                default_ttl = min(60, maximum)

                def ttl_changed(event: Any) -> None:
                    raw = str(event.target.value)
                    refresh = document.getElementById("cred-refresh")
                    if raw.isdecimal() and int(raw) > 0:
                        refresh.max = raw

                default_refresh = max(1, default_ttl * 3 // 4)
                with t.div(
                    classes="credential-durations",
                    on_input=lambda _event: update_timeline(current_limit()),
                ):
                    number(
                        "トークンの有効期限（分）",
                        "cred-ttl",
                        default_ttl,
                        1,
                        maximum,
                        on_change=ttl_changed,
                        required=input_rule("cred-ttl"),
                    )
                    number(
                        "更新を開始できる経過時間（分）",
                        "cred-refresh",
                        default_refresh,
                        1,
                        default_ttl,
                        required=input_rule("cred-refresh"),
                    )
                draw_timeline(default_ttl, default_refresh)


def remember(ctx: dict[str, Any], result: dict[str, Any], mode: str) -> None:
    """発行結果を再表示用に保存する。"""
    ctx["issued_key"] = {
        "subject": ctx["me"]["subject"],
        "mode": mode,
        "client_id": result.get("client_id"),
        "token": result.get("access_token"),
        "secret": result.get("client_secret"),
        "expires_in": result.get("expires_in"),
        "refresh_after": result.get("refresh_after"),
        "expires_at": result.get("expires_at"),
        "refresh_at": result.get("refresh_at"),
        "api_ids": result.get("api_ids", []),
        "operations": result.get("operations", {}),
        "environments": result.get("environments", {}),
        "ttl_minutes": result.get("ttl_minutes"),
        "refresh_minutes": result.get("refresh_minutes"),
    }


def creation_form(
    ctx: dict[str, Any],
    field: Callable[..., None],
    btn: Callable[..., object],
    reload: Callable[[], Awaitable[None]],
    projects: Sequence[tuple[str, str]],
) -> None:
    """プロジェクトを選び、その発行条件を入力する。"""
    owner = ctx["me"]["subject"]
    named = dict(projects)
    opts = ctx.get("credential_options", {})
    loaded = opts.get("owner") == owner and opts.get("project") in named

    async def prepare(target: str = "") -> None:
        selected = target or val("credential-project")
        mode = val("cred-mode") if loaded else "bearer"
        form = document.getElementById("credential-creation") if loaded else None
        if form:
            form.inert = True
        try:
            response = await access_api.options(selected)
        finally:
            if form:
                form.inert = False
        if (ctx.get("me") or {}).get("subject") == owner:
            if loaded and selected == opts["project"] and response == opts["data"]:
                ctx["keep_form"] = True
            else:
                ctx["credential_options"] = {
                    "owner": owner,
                    "project": selected,
                    "data": response,
                    "mode": mode,
                }

    def project_picker() -> None:
        with t.div(classes="credential-project"):
            field(
                "発行先プロジェクト",
                "credential-project",
                options=projects,
                text=opts["project"] if loaded else "",
            )
            btn("発行条件を確認", prepare, intent="view")

    def project_list() -> None:
        directory = ctx.get("workspace", {})
        units = {u["id"]: u for u in directory.get("units", ())}
        leads = set(directory.get("leads", ()))
        managed = [
            (key, title)
            for key, title in projects
            if key != ctx["me"].get("personal_project")
            and (
                key == opts["project"]
                or directory.get("admin")
                or any(u["id"] in leads for u in ancestors(units.get(key), units))
            )
        ]
        with t.section(classes="credential-projects work-panel"):
            with t.h2():
                t.span("管理プロジェクト")
                t.small(f"{len(managed)} 件")
            for key, title in managed:
                if key == opts["project"]:
                    t.strong(title, aria_current="true", data_icon="team")
                else:
                    btn(title, prepare, key, intent="view")
            t.small("プロジェクトを切り替えると、発行条件を再取得します。", classes="muted")

    if not projects:
        t.p("発行先のプロジェクトがありません。")
    if not loaded:
        if projects:
            project_picker()
        link("キャンセル", "keys", button=True)
        return
    with t.div(id="credential-creation"):
        render_form(
            ctx,
            opts["project"],
            opts["data"],
            field,
            btn,
            reload,
            project_picker=project_picker,
            project_list=project_list,
            initial_mode=opts.get("mode", "bearer"),
        )


def credentials_view(
    ctx: dict[str, Any],
    btn: Callable[..., object],
    reload: Callable[[], Awaitable[None]],
    projects: Sequence[tuple[str, str]],
) -> None:
    """認証情報の一覧と操作を表示する。"""
    owner = ctx["me"]["subject"]
    secret: dict[str, Any] = ctx.get("issued_key") or {}

    async def clear() -> None:
        ctx.pop("issued_key", None)

    async def copy(value: str) -> None:
        try:
            await window.navigator.clipboard.writeText(value)
        except Exception as exc:
            raise client.InputError("表示されている値を選択して手動でコピーしてください。") from exc
        ctx["message"] = "✓ コピーしました"

    async def reveal() -> None:
        if ctx.get("issued_key") is secret and (ctx.get("me") or {}).get("subject") == owner:
            secret["disclosed"] = True

    if secret.get("mode") and secret.get("subject") == owner:
        with t.section(classes="box", aria_label="発行・取得結果"):
            t.h2("発行したAPIキー")
            t.p(MODES[secret["mode"]])
            if secret.get("client_id"):
                t.p(
                    "クライアントID　" + secret["client_id"],
                    classes="mono",
                    id="credential-value-client-id",
                )
            if secret.get("disclosed"):
                for label, k in (("アクセストークン", "token"), ("クライアントシークレット", "secret")):
                    if secret.get(k):
                        t.h3(label)
                        t.code(secret[k], classes="code", id="credential-value-" + k)
                        btn(label + "をコピー", copy, secret[k], intent="execute")
                t.p("この表示を閉じる前に、必要な値を保管してください。")
            elif secret.get("token") or secret.get("secret"):
                t.p("秘密の値は非表示です。表示すると、この画面を閉じるまで確認できます。")
                btn("秘密の値を表示", reveal, intent="view")
            if secret.get("token") and isinstance(secret.get("expires_in"), int):
                t.p(
                    f"取得時点の残り有効時間　{secret['expires_in'] // 60}分{secret['expires_in'] % 60}秒"
                )
                if isinstance(secret.get("refresh_after"), int):
                    t.p(
                        f"次回更新まで　{secret['refresh_after'] // 60}分{secret['refresh_after'] % 60}秒"
                    )
            for key, text in (("expires_at", "有効期限"), ("refresh_at", "更新できる最初の時刻")):
                if isinstance(moment := secret.get(key), int):
                    t.p(text + "　" + local_time(datetime.fromtimestamp(moment, UTC).isoformat()))
            if (ttl := secret.get("ttl_minutes")) is not None:
                t.p(f"設定した有効期間　{ttl}分、更新開始　{secret['refresh_minutes']}分後")
            names = {item["id"]: item["name"] for item in ctx.get("key_assets", [])}
            for asset_id in secret.get("api_ids", ()):
                with t.div():
                    t.strong(names.get(asset_id, asset_id))
                    if env := secret.get("environments", {}).get(asset_id):
                        t.p("許可した環境　" + ENVIRONMENT_LABELS[env])
                    ops = secret.get("operations", {}).get(asset_id)
                    if ops:
                        with t.ul():
                            for op in ops:
                                t.li(op)
                    else:
                        t.p("許可されたすべての操作")
            btn("秘密の表示を閉じる", clear, intent="view")
    rows = ctx.get("keys", [])
    t.p(
        "新しく発行したAPIキーは失効まで使えます。呼び出しには有効期限のあるアクセストークンを使い、期限に合わせて再取得してください。"
    )
    with t.div(classes="list-tools"):
        t.h2("APIキー一覧")
        if projects:
            link("APIキーを作成", "keys/create", button=True)

    if not rows:
        t.p("表示できるAPIキーはありません。", classes="empty")
        return
    directory = ctx["workspace"]
    named = {unit["id"]: unit["name"] for unit in directory.get("units", [])}
    named.update(projects)
    names = {a["id"]: a["name"] for a in ctx.get("key_assets", [])}
    visible_projects = {row["project"] for row in rows}
    filter_owner, selection = ctx.get("credential_project_filter", (None, ""))
    if filter_owner != owner or selection not in visible_projects or len(visible_projects) < 2:
        selection = ""

    def filter_project(event: Any) -> None:
        current = str(event.target.value)
        ctx["credential_project_filter"] = (owner, current)
        count = 0
        for record in document.getElementById("credential-directory-body").rows:
            record.hidden = bool(current and record.dataset.credentialProject != current)
            count += not record.hidden
        document.getElementById(
            "credential-directory-count"
        ).textContent = f"{count}件を表示（全{len(rows)}件）"

    if len(visible_projects) > 1:
        with t.div(classes="list-tools"):
            with t.label(classes="field"):
                t.span("表示するプロジェクト")
                with t.select(
                    id="credential-project-filter",
                    classes="form-select",
                    aria_label="表示するプロジェクト",
                    required=input_rule("credential-project-filter"),
                    on_change=filter_project,
                ):
                    t.option("すべてのプロジェクト", value="", selected=not selection)
                    for project in sorted(visible_projects, key=lambda p: (named.get(p, p), p)):
                        t.option(
                            named.get(project, project), value=project, selected=project == selection
                        )
            count = sum(not selection or row["project"] == selection for row in rows)
            t.p(
                f"{count}件を表示（全{len(rows)}件）",
                id="credential-directory-count",
                role="status",
            )

    async def obtain(row: dict[str, Any]) -> None:
        result = await access_api.token(row["id"])
        remember(ctx, {**row, **result}, row["mode"])
        await reload()

    async def rotate(row: dict[str, Any]) -> None:
        if window.confirm(row["name"] + " のクライアントシークレットを更新しますか？"):
            result = await access_api.rotate(row["id"])
            remember(ctx, {**row, **result}, row["mode"])
            await reload()

    async def revoke(row: dict[str, Any]) -> None:
        if window.confirm(row["name"] + " を失効しますか？"):
            await access_api.delete_key(row["id"])
            ctx.pop("issued_key", None)
            await reload()
            ctx["message"] = "APIキーを失効しました"

    users = {u["subject"]: person_label(u) for u in directory.get("users", [])}
    with result_table(
        "APIキー一覧",
        ("名前", "認証方式・所有者", "状態・期限", "対象API・許可操作", "操作"),
        body_id="credential-directory-body",
        credential_cards=True,
    ):
        for row in rows:
            mode = row.get("mode") or "legacy"
            with t.tr(
                role="row",
                data_credential_project=row["project"],
                hidden=bool(selection and row["project"] != selection),
            ):
                t.th(row["name"], scope="row", role="rowheader")
                with t.td(role="cell"):
                    t.span("認証方式・所有者", classes="credential-column-label", aria_hidden="true")
                    t.p(MODES.get(mode, "固定キー（旧方式）"))
                    t.p(
                        named.get(row["project"], row["project"])
                        + " · "
                        + ("本人限定" if row["kind"] == "personal" else "プロジェクト共有")
                    )
                    if row.get("users"):
                        t.p("利用者　" + "、".join(users.get(s, s) for s in row["users"]))
                    if mode in ("system", "app"):
                        t.small("クライアントID　" + (row.get("client_id") or row["id"]), classes="mono")
                with t.td(role="cell"):
                    t.span("状態・期限", classes="credential-column-label", aria_hidden="true")
                    t.strong("失効済み" if row["revoked"] else "有効")
                    if mode == "legacy":
                        t.p("発行から最長60分（更新不可）")
                        t.small("キーID　" + row["id"], classes="mono")
                    else:
                        t.p(
                            f"トークン有効期限 {row['ttl_minutes']}分　更新開始 {row['refresh_minutes']}分後"
                        )
                with t.td(role="cell"):
                    t.span("対象API・許可操作", classes="credential-column-label", aria_hidden="true")
                    operations = row.get("operations", {})
                    if not row["api_ids"]:
                        t.p("利用を承認されたすべてのAPI")
                        t.p("以下のAPIを除き、すべての操作" if operations else "すべての操作")
                    for asset in row["api_ids"] or operations:
                        ops = operations.get(asset)
                        with t.div():
                            t.strong(names.get(asset, asset))
                            if env := row.get("environments", {}).get(asset):
                                t.div("環境　" + ENVIRONMENT_LABELS[env])
                            if ops:
                                for operation in ops:
                                    t.div(operation, classes="mono")
                            else:
                                t.div("すべての操作" if ops is None else "許可された操作なし")
                    if mode == "app":
                        t.small(
                            "アプリと利用者本人の両方に許可された操作だけを実行できます。"
                            if not row["revoked"]
                            else "失効前の設定です。現在は実行できません。",
                            classes="muted",
                        )
                with t.td(role="cell"):
                    t.span("操作", classes="credential-column-label", aria_hidden="true")
                    manager = (
                        directory["admin"]
                        or row["creator"] == owner
                        or row["kind"] == "shared"
                        and row["project"] in directory["leads"]
                    )
                    if row["revoked"]:
                        t.small("操作なし", classes="muted")
                    else:
                        with t.details():
                            if mode == "legacy":
                                t.summary("外部からの呼び出し方")
                                t.pre(
                                    "Authorization: Bearer <共有キー>"
                                    if row["kind"] == "shared"
                                    else "Authorization: Bearer <本人のアクセストークン>\nX-API-Key: <本人専用キー>",
                                    classes="code",
                                )
                            else:
                                t.summary("トークンの取得と呼び出し方")
                                if row["mode"] == "bearer":
                                    t.p(
                                        "取得・更新ボタンでトークンを取得できます。外部から更新する場合は、本人のログイントークンをヘッダーに指定します。"
                                    )
                                    t.pre(
                                        f"POST {client.prefix}/credentials/{row['id']}/token\nAuthorization: Bearer <ログイントークン>",
                                        classes="code",
                                    )
                                else:
                                    t.p("アプリまたはジョブのサーバーからトークン発行先に送信します。")
                                    request_headers = "Content-Type: application/json"
                                    if mode == "app":
                                        request_headers += (
                                            "\nAuthorization: Bearer <利用者のログイントークン>"
                                        )
                                    payload = {
                                        "client_id": row.get("client_id") or row["id"],
                                        "client_secret": "<保管したクライアントシークレット>",
                                    }
                                    t.pre(
                                        f"POST {client.prefix}/auth/token\n{request_headers}\n\n"
                                        + json.dumps(payload, ensure_ascii=False, indent=2),
                                        classes="code",
                                    )
                                t.p("APIを呼び出す際は、取得したアクセストークンを指定します。")
                                t.pre("Authorization: Bearer <アクセストークン>", classes="code")
                        with t.div(classes="btn-grouping"):
                            if (
                                (
                                    row["project"] in ctx["me"]["projects"]
                                    or row["project"] == ctx["me"].get("personal_project")
                                )
                                and mode in MODES
                                and (row["kind"] == "shared" or row["creator"] == owner)
                                and (not row.get("users") or owner in row["users"])
                                and (
                                    mode != "system"
                                    or directory["admin"]
                                    or row["project"] in directory["leads"]
                                )
                            ):
                                btn("アクセストークンを取得・更新", obtain, row, intent="execute")
                            leader = directory["admin"] or row["project"] in directory["leads"]
                            creator_can_rotate = (
                                mode == "app"
                                and row["creator"] == owner
                                and (not row.get("users") or owner in row["users"])
                            )
                            if mode in ("app", "system") and (leader or creator_can_rotate):
                                btn("シークレットを更新", rotate, row, intent="danger")
                            if manager:
                                btn("APIキーを失効", revoke, row, intent="danger")
