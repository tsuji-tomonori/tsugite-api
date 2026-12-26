"""認証情報を発行する商品・承認済みの環境・操作の選択欄を描画する。"""

from collections.abc import Callable, Iterable
from typing import Any

from content.input_rules import input_rule
from puepy import t

ACCESS_KINDS = (("personal", "approved_environments"), ("shared", "shared_environments"))
ENVIRONMENT_LABELS = {"sandbox": "検証", "staging": "準本番", "production": "本番"}


def checkbox(
    identifier: str,
    label: str,
    *,
    on_change: Callable[[Any], None] | None = None,
    selected: bool = False,
) -> None:
    """ラベル付きチェックボックスを描画する。"""
    attrs = {"on_change": on_change} if on_change else {}
    with t.label(classes="compact-row"):
        t.input(
            type="checkbox",
            id=identifier,
            checked=selected,
            **attrs,
            required=input_rule("credential-check"),
        )
        t.span(label)


def choose(
    label: str,
    identifier: str,
    choices: Iterable[tuple[str, str]],
    on_change: Callable[[Any], None] | None = None,
    *,
    required: bool | None = None,
    selected: str = "",
    disabled: bool = False,
) -> None:
    """選択肢と変更時の処理を設定する。"""
    with t.label(classes="field"):
        t.span(label)
        attrs = {"on_change": on_change} if on_change else {}
        with t.select(
            id=identifier,
            classes="form-select",
            aria_label=label,
            **attrs,
            required=required,
            disabled=disabled,
        ):
            for name, title in choices:
                t.option(title, value=name, selected=name == selected)


def scope_fields(
    assets: list[dict[str, Any]], initial_kind: str, scoped: bool, sync: Callable[[Any], None]
) -> None:
    """一つの商品と環境、複数商品、全商品の各選択方法を用意する。"""
    choose(
        "対象APIの選び方",
        "cred-scope",
        [
            *([("single", "商品と環境を1つ選ぶ")] if scoped else []),
            ("selected", "APIと操作を選ぶ"),
            *([("environment", "API・承認済み環境・操作を選ぶ")] if scoped else []),
            ("all", "利用を承認されたすべてのAPI"),
        ],
        sync,
        required=input_rule("cred-scope"),
    )
    if not scoped:
        t.p("環境を限定する新しい発行は互換版の確認後に利用できます。", classes="muted")
    if scoped:
        for owner, source in ACCESS_KINDS:
            with t.div(id="cred-quick-" + owner, hidden=owner != initial_kind):
                choose(
                    "対象API" if owner == "personal" else "共有する対象API",
                    "cred-single-" + owner,
                    [
                        ("", "承認済みの商品と環境を選択"),
                        *[
                            (f"{i}/{env}", asset["name"] + "　/　" + ENVIRONMENT_LABELS[env])
                            for i, asset in enumerate(assets)
                            for env in asset.get(source, ())
                            if env in ENVIRONMENT_LABELS
                        ],
                    ],
                    sync,
                    required=input_rule("environment"),
                )
                with t.div(classes="credential-grant", aria_live="polite"):
                    t.span("利用権", classes="muted")
                    t.span("承認済み", classes="status-chip approved")


def operation_fields(
    assets: list[dict[str, Any]], initial_kind: str, scoped: bool, sync: Callable[[Any], None]
) -> None:
    """許可する操作と対象ごとに選べる環境を、認証方式を変えても維持する。"""
    with t.section(id="cred-api-list", hidden=scoped, classes="work-panel credential-operations"):
        t.h2("実行できる操作", data_icon="shield")
        with t.div(classes="credential-targets"):
            for i, asset in enumerate(assets):
                with t.div(classes="credential-target", id=f"cred-card-{i}"):
                    with t.div(id=f"cred-pick-{i}"):
                        checkbox(f"cred-api-{i}", asset["name"], on_change=sync)
                    for owner, source in ACCESS_KINDS:
                        envs = [
                            ENVIRONMENT_LABELS[env]
                            for env in asset.get(source, ())
                            if env in ENVIRONMENT_LABELS
                        ]
                        with t.div(id=f"cred-status-{owner}-{i}", hidden=owner != initial_kind):
                            if envs:
                                t.span(
                                    "利用承認済み　" + "・".join(envs),
                                    classes="status-chip approved",
                                )
                            else:
                                t.small("承認済みの環境なし", classes="muted")
                    with t.div(id=f"cred-detail-{i}", hidden=True):
                        for owner, source, label in (
                            ("personal", "approved_environments", "本人が使う環境"),
                            ("shared", "shared_environments", "共有で使う環境"),
                        ):
                            with t.div(id=f"cred-env-{owner}-field-{i}", hidden=True):
                                choose(
                                    asset["name"] + "：" + label,
                                    f"cred-env-{owner}-{i}",
                                    [
                                        ("", "承認済みの環境を選ぶ"),
                                        *[
                                            (env, ENVIRONMENT_LABELS[env])
                                            for env in asset.get(source, ())
                                            if env in ENVIRONMENT_LABELS
                                        ],
                                    ],
                                    sync,
                                    required=input_rule("environment"),
                                )
                        choose(
                            asset["name"] + "で許可する操作",
                            f"cred-actions-{i}",
                            [("all", "すべての操作"), ("selected", "操作を指定")],
                            sync,
                            required=input_rule("cred-actions"),
                        )
                        with t.div(id=f"cred-ops-{i}", hidden=True):
                            for j, op in enumerate(asset["operations"]):
                                checkbox(f"cred-op-{i}-{j}", op)
            if not assets:
                t.p("選択できるAPIがありません。")
