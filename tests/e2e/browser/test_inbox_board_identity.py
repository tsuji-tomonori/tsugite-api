"""届いた公開申請とボードの同じタスクで審査対象や操作が一致するか確かめる。"""

import re

import pytest
from playwright.sync_api import Locator, expect

from tests.e2e.browser.test_requirement_flows import PortalSession, open_portal, portal_session
from tests.support.catalog import FORM, headers
from tests.support.catalog_journey import navigate, open_product_page

__all__ = ["portal_session"]


def expect_review_details(detail: Locator, title: str, asset: str, key: str) -> None:
    """両導線で現在の審査段階と当該商品だけを指す操作を照合する。"""
    expect(detail.get_by_role("heading", name=title, exact=True)).to_be_visible()
    expect(detail).to_contain_text(f"タスクキー　{key}")
    expect(detail).to_contain_text("公開承認依頼")
    expect(detail).to_contain_text("第1段階　管理者")
    expect(detail.get_by_role("textbox", name="判断理由（必須）", exact=True)).to_have_value("")
    expect(detail.get_by_role("button", name="この段階を承認")).to_be_enabled()
    expect(detail.get_by_role("button", name="却下", exact=True)).to_be_enabled()
    expect(detail.get_by_role("button", name="回答を送信")).to_have_count(0)
    expect(detail.get_by_role("link", name="申請の詳細")).to_have_attribute("href", f"#/api/{asset}")


@pytest.mark.parametrize(
    ("width", "mode"),
    (
        pytest.param(
            390,
            "light",
            id="mobile-light",
            marks=pytest.mark.case_detail("狭幅の明色で、二つの入口が同じ審査を示す。"),
        ),
        pytest.param(
            390,
            "dark",
            id="mobile-dark",
            marks=pytest.mark.case_detail("狭幅の暗色で、二つの入口が同じ審査を示す。"),
        ),
        pytest.param(
            1440,
            "light",
            id="wide-light",
            marks=pytest.mark.case_detail("通常幅の明色で、二つの入口が同じ審査を示す。"),
        ),
        pytest.param(
            1440,
            "dark",
            id="wide-dark",
            marks=pytest.mark.case_detail("通常幅の暗色で、二つの入口が同じ審査を示す。"),
        ),
    ),
)
def test_inbox_and_board_show_same_publication_review(
    portal_session: PortalSession, width: int, mode: str
) -> None:
    """管理者が二つの入口から同じ公開審査段階を選べ、別の申請と取り違えない。"""
    api, page, capture = portal_session
    owner, admin = (headers(api, role) for role in ("provider", "admin"))
    titles = ("合成倉庫の棚卸審査", "別の合成倉庫の審査")
    assets = []
    for index, title in enumerate(titles):
        row = (
            api.post(
                "/api/apis",
                headers=owner,
                json={**FORM, "name": title, "slug": f"review-source-{index}"},
            )
            .raise_for_status()
            .json()
        )
        assets.append(row["id"])
        api.put(
            f"/api/apis/{row['id']}/publication",
            params={"published": True},
            headers=owner,
        ).raise_for_status()
    wanted = assets[0]
    rows = api.get("/api/publication-requests", headers=admin).raise_for_status().json()
    keys = {row["id"]: f"REV-{row['tasks'][0]['task_id']}" for row in rows if row["id"] in assets}
    assert len(keys) == 2 and keys[wanted] != keys[assets[1]]
    suffix = f"#/tasks/{keys[wanted]}/publication/{wanted}"
    expected = str(api.base_url).rstrip("/") + "/" + suffix

    page.set_viewport_size({"width": width, "height": 844})
    open_portal(api, page, "管理者")
    page.get_by_label("表示モード").select_option(mode)
    expect(page.locator("html")).to_have_attribute("data-mode", mode)
    writes = []
    page.on(
        "request",
        lambda req: (
            writes.append(req.method)
            if "/api/" in req.url and req.method in {"POST", "PUT", "PATCH", "DELETE"}
            else None
        ),
    )
    navigate(page, "届いた申請")
    inbox = page.get_by_role("link", name=titles[0], exact=True)
    expect(inbox, "[inbox-board-same-stage]").to_have_attribute("href", suffix)
    expect(page.get_by_role("link", name=titles[1], exact=True)).not_to_have_attribute("href", suffix)
    inbox.press("Enter")
    expect(page, "[inbox-board-same-stage]").to_have_url(expected)
    detail = page.get_by_role("region", name="タスク詳細")
    expect_review_details(detail, titles[0], wanted, keys[wanted])
    expect(detail.get_by_role("heading", name=titles[1], exact=True)).to_have_count(0)
    capture(page, "inbox-publication", "届いた申請から選んだ公開審査の段階と操作")

    navigate(page, "自分の対応待ち")
    pending = page.get_by_role("region", name="要対応", exact=True)
    expect(pending.get_by_role("button", name=re.compile(titles[1]))).to_have_count(1)
    card = pending.get_by_role("button", name=re.compile(titles[0]))
    expect(card.locator(".task-kind")).to_have_text("公開承認依頼")
    expect(card.locator(".task-context")).to_contain_text("提供元")
    expect(card.locator(".task-context"), "[publication-review-scope]").to_contain_text("設定環境")
    for label in ("検証", "本番"):
        expect(card.locator(".task-context")).to_contain_text(re.compile(label))
    expect(card.locator(".task-context")).to_contain_text(re.compile(r"\d+分前"))
    expect(card.locator(".task-owner")).to_contain_text("第1段階")
    card.press("Enter")
    expect(page, "[inbox-board-same-stage]").to_have_url(expected)
    expect_review_details(detail, titles[0], wanted, keys[wanted])
    expect(detail.get_by_role("heading", name=titles[1], exact=True)).to_have_count(0)
    capture(page, "board-publication", "ボードでも同じキーと段階の公開審査を表示")
    detail.get_by_role("link", name="申請の詳細").press("Enter")
    open_product_page(page, "アクセス制御")
    page.go_back()
    tabs = page.get_by_role("navigation", name="商品の情報")
    expect(tabs.locator('[aria-current="page"]')).to_have_text("API操作")
    page.go_forward()
    expect(tabs.locator('[aria-current="page"]')).to_have_text("アクセス制御")
    page.get_by_role("link", name="タスク詳細へ戻る").press("Enter")
    expect(page, "[review-product-return]").to_have_url(expected)
    expect_review_details(detail, titles[0], wanted, keys[wanted])
    page.get_by_role("link", name="タスクボードへ戻る").press("Enter")
    expect(card).to_be_focused()
    assert writes == []
