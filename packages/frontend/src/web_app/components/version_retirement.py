"""選んだ商品の環境別の終了予定を登録する。"""

from typing import Any

from apis import client, products
from content.button_style import button_classes
from content.portal_labels import LABEL
from js import document, window
from puepy import t
from routing.portal_navigation import go
from runtime.portal_ui import ctx, value

from components.catalog import asset_icon
from components.controls import btn, field, link


async def load_version(page: str) -> None:
    """対象商品の現在の版と終了予定を取得する。"""
    ctx["retiring_version"] = await products.asset(page.partition("/")[2])


async def schedule() -> None:
    """対象と時刻を確認し、選択した環境の提供終了を予約する。"""
    old = ctx["retiring_version"]
    env, new, ends = value("retirement-env"), value("retirement-successor"), value("retirement-date")
    if not new or not ends:
        raise client.InputError("移行先とタイムゾーン付きの終了日時を入力してください")
    if not window.confirm(
        f"{old['name']}の{LABEL[env]}を {ends} で終了しますか？旧版の利用者に移行先 {new} を通知します。"
    ):
        ctx["keep_form"] = True
        return
    await products.schedule_retirement(
        old["id"], env, {"successor": new, "ends_at": ends, "revision": old["revision"]}
    )
    await go("api/" + old["id"])
    ctx["message"] = "旧版の提供終了を予約しました"


def view() -> None:
    """公開版の利用者に通知する終了日時と移行先を入力する。"""
    old = ctx.get("retiring_version")
    if not old or old["owner"] not in ctx["me"]["owners"]:
        t.p("この商品の終了予定を設定する権限がありません。")
        return
    choices = [
        (env, LABEL.get(env, env)) for env in old["environments"] if env not in old["retirements"]
    ]
    if not choices:
        t.p("終了予定を設定できる環境はありません。")
        return

    def select_environment(event: Any) -> None:
        env = str(event.currentTarget.value)
        document.getElementById("retirement-env").value = env
        for key, _ in choices:
            document.getElementById("retirement-choice-" + key).ariaPressed = str(key == env).lower()

    with t.div(classes="work-pair retirement-pair"):
        with t.section(classes="work-panel retirement-versions", aria_label="提供終了の対象"):
            t.h2("提供終了の対象")
            version = (old.get("releases") or [{}])[0].get("api_version", "")
            for index, (env, label) in enumerate(choices):
                with t.button(
                    type="button",
                    id="retirement-choice-" + env,
                    classes=button_classes("view"),
                    on_click=select_environment,
                    aria_pressed=str(index == 0).lower(),
                    value=env,
                ):
                    asset_icon(old["name"])
                    with t.span():
                        t.strong(old["name"])
                        t.small(label + ("　／　" + version if version else ""))
                        status = old.get("provider_version_status", {}).get(env, {})
                        if type(count := status.get("effective_records")) is int:
                            t.small(f"有効な利用権の記録　{count}件")
        with t.section(classes="work-panel"):
            t.h2("旧版の掲載管理", data_icon="calendar")
            field("終了する環境", "retirement-env", options=choices, on_change=select_environment)
            field("移行先のAPI識別名", "retirement-successor")
            field(
                "終了日時（タイムゾーン付き）",
                "retirement-date",
                placeholder="2027-01-31T23:59:00+09:00",
            )
            t.p(
                old["name"] + "の旧版を利用中の対象に、移行先と終了日時を通知します。",
                classes="info-line",
            )
            with t.div(classes="btn-grouping"):
                if old.get("id"):
                    link("キャンセル", "api/" + old["id"], button=True)
                btn("提供終了を予約", schedule, intent="danger")
