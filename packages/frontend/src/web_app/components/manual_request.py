"""手動HTTPリクエストの操作欄を表示する。"""

from __future__ import annotations

import asyncio
from time import perf_counter
from typing import Any
from urllib.parse import urlsplit

from apis import client
from apis.invocation import CREDENTIAL_MODES, fetch
from apis.manual import METHODS, apply_key, request_options
from content.button_style import button_classes
from content.input_rules import input_rule
from js import document, window
from puepy import t
from runtime.portal_ui import ctx
from runtime.request_history import remember

from components.controls import field


async def send(button: Any, output: Any) -> None:
    """入力内容を送信して応答を表示する。"""
    subject = (ctx.get("me") or {}).get("subject")
    try:

        def entered(name: str) -> str:
            return str(document.getElementById("manual-" + name).value)

        url = entered("url").strip()
        options = request_options(url, entered("method"), entered("headers"), entered("body"))
        if selected := entered("key"):
            key = ctx["manual_keys"].get(selected)
            if not key:
                raise client.InputError("利用するAPIキーを選び直してください")
            await apply_key(url, str(window.location.origin), options, key)
        retain = bool(document.getElementById("manual-save-inputs").checked)
        parts = urlsplit(url)
        saved_url = url if retain else parts.scheme + "://" + parts.netloc + parts.path
        saved_body = options.get("body", "") if retain else ""
        started = perf_counter()
        try:
            response = await fetch(url, **options)
        except Exception as exc:
            raise client.ResponseError(
                "応答を取得できませんでした。接続先のURL、CORS設定、リダイレクトの有無を確認してください。"
            ) from exc
        remember(
            {
                "url": saved_url,
                "method": options["method"],
                "status": response.status,
                "draft": {"body": saved_body},
            },
            subject,
        )
        body = await response.string()
        result = f"HTTP {response.status}"
        if (
            parts.path.startswith(client.prefix + "/invoke/")
            and str(getattr(getattr(window, "location", None), "origin", ""))
            == f"{parts.scheme}://{parts.netloc}"
        ):
            elapsed_ms = (perf_counter() - started) * 1000
            result += f"\n所要時間（ブラウザー計測）　{elapsed_ms:.1f} ms"
            if trace := response.headers.get("x-request-id"):
                result += f"\nリクエストID　{trace}"
        output.textContent = f"{result}\n{body[:12000]}"
        if len(body) > 12000:
            output.textContent += "\n（先頭12,000文字まで表示）"
    except Exception as exc:
        output.textContent = str(exc)
    finally:
        button.disabled = False
        button.removeAttribute("aria-busy")
        button.textContent = "指定したURLに送信"


def submit(event: Any) -> None:
    """送信ボタンから非同期処理を起動する。"""
    button = event.currentTarget
    if button.disabled:
        return
    button.disabled = True
    button.setAttribute("aria-busy", "true")
    button.textContent = "送信中"
    output = document.getElementById("manual-response")
    output.textContent = "呼び出し中…"
    asyncio.ensure_future(send(button, output))


def view() -> None:
    """URL・メソッド・ヘッダー・本文の入力欄を表示する。"""
    with t.section(classes="box"):
        t.h2("URLを直接指定")
        t.p(
            "継手APIの呼び出しURLには、自分が利用できるAPIキーを選べます。外部URLの認証はヘッダー欄に入力してください。"
        )
        entry = ctx.get("console_context", {})
        if "url" not in entry:
            entry = {}
        field(
            "HTTPメソッド",
            "manual-method",
            text=entry.get("method", ""),
            options=[(m, m) for m in METHODS],
        )
        field(
            "リクエストURL",
            "manual-url",
            text=entry.get("url", ""),
            placeholder="https://api.example.jp/items?limit=10",
        )
        keys = ctx.get("manual_keys", {})
        choices = [("", "キーを使用しない")]
        for key in keys.values():
            kind = "個人" if key["kind"] == "personal" else "共有"
            mode = CREDENTIAL_MODES.get(key["mode"], "APIキー")
            choices.append((key["id"], f"{key['name']}（{kind}） · {key['project']} · {mode}"))
        field("APIキー（任意）", "manual-key", options=choices)
        if not keys:
            t.a("利用できるAPIキーを確認", href="#/keys")
        field(
            "ヘッダー（任意）",
            "manual-headers",
            textarea=True,
            placeholder="Accept: application/json",
        )
        field(
            "本文（任意）",
            "manual-body",
            textarea=True,
            text=entry.get("draft", {}).get("body", ""),
        )
        with t.label(classes="scope-choice"):
            t.input(type="checkbox", id="manual-save-inputs", required=input_rule("manual-save-inputs"))
            t.span("クエリと本文もこの端末の履歴に保存（認証ヘッダーは毎回入力）")
        t.button("指定したURLに送信", type="button", classes=button_classes("execute"), on_click=submit)
    with t.section(classes="work-panel response-panel"):
        t.h2("レスポンス", data_icon="code")
        t.pre("まだ送信していません。", id="manual-response", classes="code", aria_live="polite")
