"""作成を中止したときに一覧へ戻り、送信も保存も行われないことを確認する。"""

from urllib.parse import urlsplit

import pytest
from playwright.sync_api import expect

from packages.tools.design.creation_requirements import FORMS, Creation
from tests.e2e.browser.test_requirement_flows import PortalSession, open_portal
from tests.e2e.browser.test_requirement_flows import portal_session as portal_session
from tests.support.catalog import approved, headers
from tests.support.catalog_journey import confirm_credential_options, navigate


@pytest.mark.parametrize(
    "form",
    [
        pytest.param(form, id=form.route, marks=pytest.mark.case_detail(form.entry + "を中止する"))
        for form in FORMS
    ],
)
def test_cancel_creation(portal_session: PortalSession, form: Creation):
    """入力を中止すると元の一覧が再表示され、業務更新の送信と保存結果の変更がともにゼロになる。"""
    api, page, capture = portal_session
    actor = headers(api, form.persona)
    consumer = headers(api, "consumer") if form.persona != "consumer" else actor
    if form.route in {"keys", "alerts"}:
        provider = actor if form.persona == "provider" else headers(api, "provider")
        approved(api, provider, consumer)
    role = {"consumer": "利用チーム", "provider": "提供チーム", "admin": "管理者"}[form.persona]
    open_portal(api, page, role)
    navigate(page, form.menu)
    list_url = page.url
    reader = consumer if form.route == "notifications" else actor

    def snapshot():
        return api.get("/api" + form.collection, headers=reader).raise_for_status().json()

    before = snapshot()
    writes = []

    def observe(request):
        path = urlsplit(request.url).path
        if request.method in {"POST", "PUT", "PATCH", "DELETE"} and path.startswith("/api/"):
            if path != "/api/auth/session":
                writes.append((request.method, path))

    page.on("request", observe)
    create = page.get_by_role("link", name=form.entry, exact=True)
    create.click()
    expect(page).to_have_url(f"{str(api.base_url).rstrip('/')}/#/{form.route}/create")
    if form.route == "keys":
        confirm_credential_options(page)
        page.get_by_label("APIキーの名前").fill("中止するキー")
    elif form.route == "members":
        page.get_by_label("ユーザー名（メールアドレス）（必須）", exact=True).fill("cancel@example.test")
        page.get_by_label("氏名（必須）", exact=True).fill("中止 花子")
        page.get_by_label("所属プロジェクト").select_option("finance")
    elif form.route == "notifications":
        page.get_by_label("送信先", exact=True).select_option("finance")
        page.get_by_label("件名").fill("中止する通知")
        page.get_by_label("お知らせ本文").fill("配信前に中止します")
    elif form.route == "inquiries":
        page.get_by_label("問い合わせ内容").fill("送信前に中止します")
    elif form.route in {"departments", "projects"}:
        page.get_by_label("名称", exact=True).fill("中止する組織")
        page.get_by_label("識別子", exact=True).fill("cancel-unit")
    else:
        page.get_by_label("しきい値（件）").fill("17")
    page.get_by_role("link", name="キャンセル", exact=True).click()
    expect(page).to_have_url(list_url)
    expect(create).to_be_visible()
    expect(page.locator("#app")).not_to_have_attribute("aria-busy", "true")
    assert writes == [], (form.route, writes)
    assert snapshot() == before, form.route
    capture(page, "cancelled-create", f"{form.entry}を中止して元の一覧に復帰")
