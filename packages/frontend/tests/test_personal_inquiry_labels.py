"""本人ログからの問い合わせは、現在表示できる対象の名前だけを引き継ぐ。"""

import asyncio
from collections.abc import Callable
from types import ModuleType
from unittest.mock import AsyncMock

import pytest
from test_access_log_detail import ROW
from test_components import render
from test_required_people_support import content


def test_personal_inquiry_joins_the_exact_visible_product_and_project(
    portal_module: Callable[[str], ModuleType], monkeypatch: pytest.MonkeyPatch
) -> None:
    """同じ本人一覧から来た呼び出しの名前・操作・環境を、元の詳細と一緒に表示する。"""
    actions = portal_module("actions.logs")
    activity = portal_module("actions.activity")
    component = portal_module("components.logs")
    actions.ctx["me"] = {"subject": "consumer", "projects": ["finance"]}
    workspace = {
        "my_units": ["finance"],
        "units": [
            {"id": "finance", "name": "会計", "kind": "project"},
            {"id": "other", "name": "別プロジェクト", "kind": "project"},
        ],
    }
    dims = [
        {"asset_id": "inventory", "project": "finance", "name": "棚の照会"},
        {"asset_id": "inventory", "project": "other", "name": "別の所属の表示"},
        {"asset_id": "other", "project": "finance", "name": "別の商品"},
        {"asset_id": "broken", "project": "finance", "name": None},
    ]
    load = AsyncMock(return_value=activity.LoadedDimensions(workspace, dims))
    rows = AsyncMock()
    monkeypatch.setattr(actions, "load_dimensions", load)
    monkeypatch.setattr(actions, "fetch_log_rows", rows)
    monkeypatch.setattr(actions, "route", lambda: "logs")
    asyncio.run(actions.load_logs("logs"))
    load.assert_awaited_once_with("personal")
    rows.assert_awaited_once()

    bar = render(component.inquiry_log_summary, {**ROW, "status": 502, "environment": "production"})[1]
    values = {
        content(entry.getElementsByTagName("th")[0]): content(entry.getElementsByTagName("td")[0])
        for entry in bar.getElementsByTagName("tr")
    }
    assert values["商品"] == "棚の照会" and values["所属（利用プロジェクト）"] == "会計", (
        "[personal-log-exact-project]"
    )
    assert actions.inquiry_labels({**ROW, "actor": "another-synthetic-user"}) == ("未確認", "未確認"), (
        "[personal-log-label-owner]"
    )
    assert values["リクエストID"] == ROW["request_id"]
    assert values["結果"] == "サーバーエラー（HTTP 502）"
    assert values["操作"] == "GET /items" and values["環境"] == "本番"
    assert values["処理時間"] == "357 ms" and "応答" in values
    assert "別の所属" not in bar.toxml() and "別の商品" not in bar.toxml()

    actions.ctx["me"]["projects"] = []
    assert actions.inquiry_labels(ROW) == ("棚の照会", "未確認")
    actions.ctx["me"]["subject"] = "another-synthetic-user"
    assert actions.inquiry_labels(ROW) == ("未確認", "未確認")


def test_personal_inquiry_does_not_infer_missing_or_ambiguous_names(
    portal_module: Callable[[str], ModuleType],
) -> None:
    """名前の不明な旧直接リンクや、別のログや候補が混在する場合は推定しない。"""
    actions = portal_module("actions.logs")
    activity = portal_module("actions.activity")
    component = portal_module("components.logs")
    actions.ctx["me"] = {"subject": "consumer", "projects": ["finance"]}
    assert actions.inquiry_labels(ROW) == ("未確認", "未確認")
    dimensions = activity.LoadedDimensions(
        {"my_units": ["other"], "units": [{"id": "finance", "kind": "project", "name": "不明な所属"}]},
        [
            {"asset_id": "inventory", "project": "finance", "name": "同じIDの一候補"},
            {"asset_id": "inventory", "project": "finance", "name": "同じIDの別候補"},
        ],
    )
    actions.ctx["personal_log_labels"] = actions.personal_log_labels("consumer", dimensions)
    assert actions.inquiry_labels(ROW) == ("未確認", "未確認")
    assert actions.inquiry_labels({**ROW, "actor": "another-synthetic-user"}) == ("未確認", "未確認")
    summary = content(render(component.inquiry_log_summary, ROW)[1])
    assert summary.count("未確認") == 2 and "同じID" not in summary and "不明な所属" not in summary


def test_personal_inquiry_destination_is_explained_only_for_own_log_route(
    portal_module: Callable[[str], ModuleType],
) -> None:
    """同じIDを添える案内は、本人ログの既存のフォームにだけ表示する。"""
    chat = portal_module("components.chat_views")
    ctx: dict[str, object] = {}

    def draw(path: str) -> str:
        def show() -> None:
            chat.home(ctx, lambda: None, log=ROW, path=path, inquiry_only=True)

        return content(render(show)[1])

    key = str(ROW["request_id"])
    personal = draw("logs/id?view=inquiry")
    assert "送信先：運営" in personal and "このリクエストIDを添えて送信します" in personal
    assert "リクエストID　" + key in personal
    audit = draw("audit-logs/id?view=inquiry")
    assert "送信先：運営" not in audit and "リクエストID　" + key in audit


def test_personal_inquiry_ignores_labels_from_an_older_list_read(
    portal_module: Callable[[str], ModuleType], monkeypatch: pytest.MonkeyPatch
) -> None:
    """同じ画面に戻ったとき、以前の未完了の読み出しで最新の表示名を置き換えない。"""
    actions = portal_module("actions.logs")
    activity = portal_module("actions.activity")
    actions.ctx["me"] = {"subject": "consumer", "projects": ["finance"]}
    monkeypatch.setattr(actions, "fetch_log_rows", AsyncMock())
    monkeypatch.setattr(actions, "route", lambda: "logs")

    async def flow() -> None:
        waiting = asyncio.Event()
        resume = asyncio.Event()
        first = True

        async def dimensions(_scope: str) -> object:
            nonlocal first
            title = "新しい名前"
            if first:
                first = False
                title = "古い名前"
                waiting.set()
                await resume.wait()
            return activity.LoadedDimensions(
                {}, [{"asset_id": "inventory", "project": "finance", "name": title}]
            )

        monkeypatch.setattr(actions, "load_dimensions", dimensions)
        older = asyncio.create_task(actions.load_logs("logs"))
        await waiting.wait()
        await actions.load_logs("logs")
        resume.set()
        await older

    asyncio.run(flow())
    assert actions.inquiry_labels(ROW) == ("新しい名前", "未確認")


def test_personal_log_tabs_use_original_urls_for_the_same_record(
    portal_module: Callable[[str], ModuleType],
) -> None:
    """現在地だけを選択状態とし、リクエストIDを変えず詳細・問い合わせ・チャットへ移動する。"""
    component = portal_module("components.work_tabs")
    component.ctx["log_detail"] = ("logs/id", {"request_id": "id+/="}, "", "inquiry")
    dom = render(component.section_tabs, "logs/", "logs")[1]
    record, inquiry, chat = dom.getElementsByTagName("a")
    assert record.getAttribute("href") == "#/logs/id%2B%2F%3D"
    assert inquiry.getAttribute("href") == "#/logs/id%2B%2F%3D?view=inquiry"
    assert inquiry.getAttribute("aria-current") == "page"
    assert chat.getAttribute("href") == "#/logs/id%2B%2F%3D?view=chat"
    assert record.getAttribute("aria-current") == chat.getAttribute("aria-current") == "false"
