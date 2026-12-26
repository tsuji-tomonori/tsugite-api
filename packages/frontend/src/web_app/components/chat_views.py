"""チャットと問い合わせの操作欄を表示する。"""

from __future__ import annotations

import asyncio
from collections.abc import Callable
from time import monotonic
from typing import Any
from urllib.parse import quote

from apis import client
from apis import messages as messages_api
from apis.messages import post_inquiry, wait_for_result
from content.access_log_display import LOG_QUESTIONS, answer_log_question
from content.button_style import button_classes
from content.input_rules import input_rule
from js import document, window
from puepy import t

from components.inquiry_form import inquiry_form
from components.product_description import description_excerpt
from components.work_tabs import panel_tabs

SUGGESTIONS = ("在庫を確認できるAPIを探して", "APIキーを発行する手順を教えて")
ENVIRONMENTS = {"sandbox": "検証", "staging": "準本番", "production": "本番"}


def uuid() -> str:
    """問い合わせ用の識別子を生成する。"""
    return str(window.crypto.randomUUID())


def position_turn(history: Any, turn: Any, *, focus: bool = False) -> None:
    """ページを移動せず、会話欄の中で選んだ質問を先頭に寄せる。"""
    if focus:
        options = window.Object.new()
        options.preventScroll = True
        turn.focus(options)
    history.scrollTop += turn.getBoundingClientRect().top - history.getBoundingClientRect().top


def refresh(render: Callable[[], None], path: str, selected: int | None = None) -> None:
    """表示中の画面だけを再描画し、履歴から選んだ質問の位置を保つ。"""
    if str(window.location.hash).lstrip("#/") not in ("", path):
        return
    key = f"chat-turn-{selected}" if selected is not None else None
    previous = document.getElementById(key) if key else None
    keep_focus = bool(previous and document.activeElement == previous)
    render()
    history = document.getElementById("chat-history")
    if history:
        turn = document.getElementById(key) if key else None
        if turn:
            position_turn(history, turn, focus=keep_focus)
        else:
            history.scrollTop = history.scrollHeight


def show_result(reply: dict[str, Any]) -> None:
    """チャットの回答を描画する。"""
    t.p(reply["answer"], classes="chat-text")
    for product in reply.get("products", []):
        with t.article(classes="chat-source"):
            with t.h3():
                t.a(product["name"], href="#/api/" + quote(product["id"], safe=""))
            if product["summary"]:
                t.p(description_excerpt(product["summary"]))
            if product["environments"]:
                t.small("・".join(ENVIRONMENTS.get(env, env) for env in product["environments"]))
    for index, guide in enumerate(reply.get("guides", [])):
        with t.details(classes="chat-source", open=index == 0):
            t.summary(guide["title"])
            with t.ol():
                for step in guide["steps"]:
                    t.li(step)
            t.p(guide["result"])
            t.a("ガイドで確認", href="#/guide/" + quote(guide["id"], safe=""))


def home(
    ctx: dict[str, Any],
    render: Callable[[], None],
    *,
    log: dict[str, Any] | None = None,
    path: str = "home",
    inquiry_only: bool = False,
) -> None:
    """質問・履歴・問い合わせの各欄を組み立てる。"""
    state_key = "log_chat" if log else "chat"
    key = log["request_id"] if log else None
    if ctx.get(state_key, {}).get("request_id") != key:
        ctx.pop(state_key, None)
    state: dict[str, Any] = ctx.setdefault(state_key, {"turns": [], "busy": False, "request_id": key})
    prefix = f"リクエストID　{key}\n" if log else ""
    turns = state["turns"]

    def redraw() -> None:
        refresh(render, path, selected=state.get("selected_turn"))

    def jump_to_turn(_event: Any, number: int) -> None:
        history = document.getElementById("chat-history")
        target = document.getElementById(f"chat-turn-{number}")
        if history and target:
            state["selected_turn"] = number
            for index in range(1, len(turns) + 1):
                item = document.querySelector(f'.chat-index [aria-controls="chat-turn-{index}"]')
                if item:
                    item.ariaPressed = str(number == index).lower()
            position_turn(history, target, focus=True)

    async def ask(question: str) -> None:
        if len(question) < 2 or state["busy"]:
            return
        state["busy"] = True
        state["task"] = asyncio.current_task()
        state["question_text"] = ""
        state.pop("selected_turn", None)
        turn: dict[str, Any] = {"question": question}
        turns.append(turn)
        del turns[:-12]
        redraw()

        start = monotonic()
        loop = asyncio.get_running_loop()
        timer: asyncio.TimerHandle

        def count_seconds() -> None:
            nonlocal timer
            counter = document.getElementById("chat-elapsed")
            if counter and ctx.get(state_key) is state:
                counter.textContent = f"{int(monotonic() - start)}秒経過"
            timer = loop.call_later(1, count_seconds)

        timer = loop.call_later(1, count_seconds)
        try:
            if log:
                answer = answer_log_question(log, question)
                reply = (
                    {"kind": "log", "answer": answer}
                    if answer
                    else {"kind": "empty", "answer": "この記録からは判断できません。"}
                )
            else:
                job_id = uuid()
                await messages_api.chat({"job_id": job_id, "question": question})
                reply = await wait_for_result(job_id)
        except asyncio.CancelledError:
            reply = {"kind": "cancelled", "answer": "回答の待機を中止しました。"}
        except Exception as exc:
            client.report(exc, "ask", route="/api/chat")
            reply = {"kind": "error", "answer": str(exc)}
        finally:
            timer.cancel()
        if ctx.get(state_key) is state:
            state.pop("task", None)
            turn["reply"] = reply
            state["busy"] = False
            redraw()

    def submit(event: Any) -> None:
        event.preventDefault()
        element = document.getElementById("chat-question")
        asyncio.ensure_future(ask(str(element.value).strip()))

    def remember_question(event: Any) -> None:
        question = str(event.target.value)
        state["question_text"] = question
        event.target.setCustomValidity(
            "質問を2文字以上入力してください。" if question and len(question.strip()) < 2 else ""
        )

    def suggestion(question: str) -> Callable[[Any], None]:
        def submit_suggestion(event: Any) -> None:
            asyncio.ensure_future(ask(question))

        return submit_suggestion

    async def send_inquiry(question: str, turn: dict[str, Any] | None = None) -> None:
        draft = state if turn is None else turn
        if draft.get("sending") or (turn is not None and turn.get("receipt")):
            return
        draft["sending"] = True
        redraw()
        try:
            receipt = await post_inquiry(draft, prefix + question)
        except Exception as exc:
            client.report(exc, "send_inquiry", route="/api/inquiries")
            draft["inquiry_error"] = str(exc)
        else:
            if turn is not None:
                turn["receipt"] = receipt
            else:
                state["receipt"] = receipt
                if inquiry_only and path.startswith("logs/"):
                    state["sent_log_inquiry"] = (receipt, question)
                turns.append(
                    {
                        "question": question,
                        "reply": {
                            "kind": "receipt",
                            "answer": "問い合わせを受け付けました。受付番号 " + receipt,
                        },
                    }
                )
                del turns[:-12]
        finally:
            draft["sending"] = False
        if ctx.get(state_key) is state:
            redraw()

    def offer_inquiry(turn: dict[str, Any]) -> None:
        if receipt := turn.get("receipt"):
            t.p("問い合わせを受け付けました。受付番号 " + receipt, role="status")
            return
        if error := turn.get("inquiry_error"):
            t.p(error, role="alert")

        def send(event: Any) -> None:
            asyncio.ensure_future(send_inquiry(turn["question"], turn))

        t.button(
            "この質問を運営に送信",
            type="button",
            classes=button_classes("execute"),
            disabled=turn.get("sending", False),
            on_click=send,
        )

    def submit_inquiry(event: Any) -> None:
        event.preventDefault()
        question = str(document.getElementById("inquiry-question").value).strip()
        asyncio.ensure_future(send_inquiry(question))

    if inquiry_only:
        with t.section(classes="box"):
            t.h2("この呼び出しについて問い合わせる")
            if path.startswith("logs/"):
                t.p("送信先：運営")
            t.p(prefix, classes="mono")
            if path.startswith("logs/"):
                t.p("このリクエストIDを添えて送信します。")
            if receipt := state.get("receipt"):
                t.p("受付番号 " + receipt, role="status")
                if path.startswith("logs/") and (sent := state.get("sent_log_inquiry")):
                    if sent[0] == receipt:
                        with t.section(aria_label="送信済みの問い合わせ"):
                            t.h3("送信済みの問い合わせ")
                            t.p(sent[1], classes="chat-text")
                t.a("自分の問い合わせ", href="#/inquiries")
            inquiry_form(state, submit_inquiry, max_length=2000 - len(prefix))
        return

    with t.section(classes="chat", aria_label="継手APIのチャット"):
        if log:
            t.h2("この呼び出しについて質問する")
            t.p(prefix, classes="mono")
        dedicated = path == "chat" and not log
        if dedicated and not turns:
            panel_tabs("相談の目的", (("chat-find", "商品を探す"), ("chat-help", "操作を調べる")))
        with t.div(classes="chat-layout"):
            if dedicated and not turns:
                with t.aside(classes="chat-index empty-index"):
                    t.h2("最近の相談")
                    t.p("質問を送信すると、この画面で相談履歴を読み返せます。", classes="muted")
            if turns and dedicated:
                with t.nav(classes="chat-index", aria_label="相談履歴"):
                    t.h2("相談履歴")
                    for number, turn in enumerate(turns, 1):
                        with t.button(
                            type="button",
                            classes=button_classes("view"),
                            aria_controls=f"chat-turn-{number}",
                            aria_pressed=str(number == state.get("selected_turn", len(turns))).lower(),
                            data_icon="chat",
                            on_click=lambda event, index=number: jump_to_turn(event, index),
                        ):
                            t.span(f"{number}. {turn['question']}", classes="chat-index-label")
            with t.div(classes="chat-conversation"):
                if not turns:
                    with t.div(classes="chat-welcome"):
                        if dedicated:
                            for index, (key, title, hint) in enumerate(
                                (
                                    (
                                        "chat-find",
                                        "どのAPIをお探しですか？",
                                        "必要なデータや、実現したいことを書いてください。",
                                    ),
                                    (
                                        "chat-help",
                                        "どの操作を調べますか？",
                                        "手順や使い方について質問できます。",
                                    ),
                                )
                            ):
                                with t.div(id=key, hidden=index != 0):
                                    t.h2(title, data_icon="chat")
                                    t.p(hint)
                                    with t.div(classes="chat-actions"):
                                        t.button(
                                            SUGGESTIONS[index],
                                            type="button",
                                            classes=button_classes("view") + " chat-suggestion",
                                            on_click=suggestion(SUGGESTIONS[index]),
                                        )
                        else:
                            if not log:
                                t.h2("どのAPIをお探しですか？")
                                t.p(
                                    "利用目的からAPIを探したり、使い方ガイドの手順を確認したりできます。"
                                )
                            with t.div(classes="chat-actions"):
                                for question in LOG_QUESTIONS if log else SUGGESTIONS:
                                    t.button(
                                        question,
                                        type="button",
                                        classes=button_classes("view") + " chat-suggestion",
                                        on_click=suggestion(question),
                                    )
                with t.div(id="chat-history", classes="chat-history", role="log", aria_label="会話"):
                    for number, turn in enumerate(turns, 1):
                        with t.article(
                            classes="chat-turn",
                            id=f"chat-turn-{number}",
                            tabindex="-1",
                            aria_label=f"質問 {number}",
                        ):
                            with t.div(classes="chat-user"):
                                t.small("あなた")
                                t.p(turn["question"], classes="chat-text")
                            with t.div(classes="chat-agent"):
                                t.small("継手API")
                                if reply := turn.get("reply"):
                                    show_result(reply)
                                    if reply["kind"] in ("cancelled", "error"):
                                        t.button(
                                            "再試行",
                                            type="button",
                                            classes=button_classes("execute"),
                                            on_click=suggestion(turn["question"]),
                                            disabled=state["busy"],
                                        )
                                    if reply["kind"] in ("empty", "outside"):
                                        offer_inquiry(turn)
                                else:
                                    t.p("回答を準備しています…", role="status", classes="chat-pending")
                                    t.span("0秒経過", id="chat-elapsed")
                                    t.button(
                                        "待機を中止",
                                        type="button",
                                        classes=button_classes("execute"),
                                        on_click=lambda event: state["task"].cancel(),
                                    )
                with t.form(classes="chat-composer", on_submit=submit):
                    with t.label(classes="field"):
                        t.span("質問")
                        t.input(
                            id="chat-question",
                            type="text",
                            required=input_rule("chat-question"),
                            minlength=2,
                            maxlength=400,
                            classes="form-control",
                            placeholder="この呼び出しについて質問を入力"
                            if log
                            else "利用目的や操作名を入力",
                            value=state.get("question_text", ""),
                            on_input=remember_question,
                        )
                    t.button(
                        "送信", type="submit", disabled=state["busy"], classes=button_classes("execute")
                    )
                with t.div(classes="chat-actions"):
                    t.a(
                        "運営に問い合わせる",
                        href="#/"
                        + (
                            path.replace("view=chat", "view=inquiry")
                            if log
                            else "inquiries/create?from=" + path
                        ),
                        classes=button_classes("view"),
                    )
                    t.a("自分の問い合わせ", href="#/inquiries")
