"""通知・チャット・問い合わせのAPIを呼び出す。"""

from __future__ import annotations

import asyncio
from typing import Any
from urllib.parse import quote, urlencode

from js import window

from apis import client


async def inquiry(data: dict[str, Any]) -> dict[str, Any]:
    """受付番号付きの問い合わせを送る。"""
    return await client.request_object("/inquiries", "POST", data)


async def inquiries(params: dict[str, Any]) -> list[dict[str, Any]]:
    """問い合わせ一覧を取得する。"""
    return await client.request_rows("/inquiries?" + urlencode(params))


async def inquiry_board(
    incoming: bool,
    open_offset: int,
    answered_offset: int,
    history_offset: int,
    awaiting_offset: int = 0,
    completed_offset: int = 0,
    actionable: bool = False,
) -> dict[str, Any]:
    """同じ時点の未回答と回答済みのページを取得する。"""
    params = {
        "incoming": str(incoming).lower(),
        "open_offset": open_offset,
        "answered_offset": answered_offset,
        "awaiting_offset": awaiting_offset,
        "completed_offset": completed_offset,
    }
    if actionable:
        params["actionable"] = "true"
    try:
        return await client.request_object("/inquiry-board?" + urlencode(params))
    except client.ResponseError as error:
        if error.status != 404:
            raise
    # 旧版では受付順に取得した一ページを両列で共有する。
    history = await inquiries({"incoming": params["incoming"], "offset": history_offset})
    return {
        "unanswered": [row for row in history[:20] if row["answer"] is None],
        "answered": [row for row in history[:20] if row["answer"] is not None],
        "history": history,
    }


async def reply(key: str, data: dict[str, Any]) -> None:
    """問い合わせの回答を送る。"""
    await client.api("/inquiries/" + key + "/reply", "PUT", data)


async def notice(data: dict[str, Any]) -> dict[str, Any]:
    """通知を配信し、送信した通知の識別子を受け取る。"""
    return await client.request_object("/notifications", "POST", data)


async def read(key: str) -> None:
    """通知を既読にする。"""
    await client.api("/notifications/" + key + "/read", "PUT")


async def notices(offset: int) -> dict[str, Any]:
    """受信した通知を取得する。"""
    return await client.request_object("/notifications?offset=" + str(offset))


async def unread() -> dict[str, Any]:
    """未読件数を取得する。"""
    return await client.request_object("/notifications/count")


async def chat(data: dict[str, Any]) -> dict[str, Any]:
    """チャットの質問を送る。"""
    return await client.request_object("/chat", "POST", data)


async def get_answer(job_id: str) -> dict[str, Any]:
    """チャットの処理結果を取得する。"""
    return await client.request_object("/chat?job_id=" + quote(job_id, safe=""))


async def post_inquiry(state: dict[str, Any], question: str, title: str = "") -> str:
    """再送時に受付番号を引き継いで問い合わせる。"""
    if not 2 <= len(question) <= 2000:
        raise client.InputError("問い合わせ内容を2〜2000文字で入力してください。")
    title = title.strip()
    if len(title) > 120:
        raise client.InputError("件名は120文字以内で入力してください。")
    if state.get("draft") != question or state.get("draft_title", "") != title:
        state.update(draft=question, draft_title=title, inquiry_id=str(window.crypto.randomUUID()))
    pending: str = state["inquiry_id"]
    data = {"inquiry_id": pending, "question": question}
    if title:
        data["title"] = title
    record = await inquiry(data)
    receipt = record.get("inquiry_id")
    if not isinstance(receipt, str) or receipt not in (pending, pending.replace("-", "")):
        raise client.ResponseError("受付番号を確認できませんでした。同じ内容で再送してください。")
    state.update(
        draft="", draft_title="", contact_text="", contact_title="", inquiry_id=None, inquiry_error=""
    )
    return receipt


async def wait_for_result(job_id: str) -> dict[str, Any]:
    """回答または待機期限まで処理結果を確認する。"""
    for attempt in range(35):
        if attempt:
            await asyncio.sleep(min(attempt, 5))
        answer = await get_answer(job_id)
        if answer["kind"] != "pending":
            return answer
    return {"kind": "error", "answer": "回答に時間がかかっています。時間をおいて再度お試しください。"}


async def shared_task(key: str, source: str) -> dict[str, Any]:
    """リンクを開いた利用者の権限で指定のタスクを取得する。"""
    return await client.request_object(
        "/tasks/" + quote(key, safe="") + "?" + urlencode({"source": source})
    )


async def task_reviews(offset: int) -> list[dict[str, Any]]:
    """自分が判断した承認依頼を一ページ取得する。"""
    return await client.request_rows("/task-reviews?offset=" + str(offset) + "&numbered=true")


async def assignment_candidates(params: dict[str, Any]) -> list[dict[str, Any]]:
    """表示中の審査段階の担当候補を取得する。"""
    return await client.request_rows("/task-assignment?" + urlencode(params))


async def assign_task(data: dict[str, Any]) -> None:
    """審査段階の所属者を設定する。"""
    await client.api("/task-assignment", "PUT", data)


async def confirm_inquiry(key: str) -> None:
    """利用者が回答を読んだ問い合わせを完了する。"""
    await client.api("/inquiries/" + key + "/confirmation", "PUT")
