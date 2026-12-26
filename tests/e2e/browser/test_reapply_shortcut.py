"""本人が却下理由を参照しながら行う再申請の操作数を検証する。"""

from urllib.parse import parse_qs, urlsplit

import pytest
from playwright.sync_api import expect

from tests.e2e.browser.test_requirement_flows import PortalSession, open_portal, portal_session, publish
from tests.support.catalog import FORM, headers, publish_asset
from tests.support.catalog_journey import choose_view, navigate, restore_cognito_session

__all__ = ["portal_session"]


@pytest.mark.parametrize(
    "width",
    [
        pytest.param(1440, id="desktop", marks=pytest.mark.case_detail("PCで再申請する")),
        pytest.param(390, id="mobile", marks=pytest.mark.case_detail("スマートフォンで再申請する")),
    ],
)
def test_reapply_shortcut(portal_session: PortalSession, width: int) -> None:
    """本人は却下理由を見ながら却下行から3操作で個人申請を再提出できる。"""
    api, page, capture = portal_session
    owner, user = headers(api, "provider"), headers(api, "consumer")
    product = {**FORM, "offers": {"sandbox": {"route": "provider", "terms": "試験用の初版規約"}}}
    url, _ = publish(api, owner, product)
    form = {"project": "finance", "personal": True, "environment": "production", "reason": "初回の目的"}
    denied_reason = "棚卸対象を明記してください。倉庫名と確認したい商品の範囲を入力してください。"
    row = api.post(url + "/requests", headers=user, json=form).raise_for_status().json()
    api.post(
        "/api/requests/" + row["id"],
        headers=owner,
        json={"action": "reject", "reason": denied_reason, "revision": row["revision"]},
    ).raise_for_status()
    page.set_viewport_size({"width": width, "height": 850})
    open_portal(api, page, "利用チーム")
    page.get_by_label("画面・API・マニュアルを検索").fill("自分の申請")
    page.locator("#global-suggestions").get_by_role("link", name="画面 自分の申請", exact=True).click()
    page.get_by_role("link", name="内容を修正して再申請").click()
    rejection = page.get_by_text("前回の却下理由　" + denied_reason, exact=True)
    expect(rejection).to_be_visible()
    expect(page.locator("#environment")).to_have_value("production")
    expect(page.locator("#grant-kind")).to_have_value("personal")
    expect(page.locator("#project")).to_have_value("finance")
    expect(page.locator("#reason")).to_have_value("初回の目的")
    capture(page, "reapply-review", "前回の却下理由と申請対象を確認")
    theme = page.get_by_label("表示モード")
    initial_mode = theme.input_value()
    purpose = page.locator("#reason")
    for mode in ("light", "dark"):
        theme.select_option(mode)
        expect(page.locator("html")).to_have_attribute("data-mode", mode)
        purpose.focus()
        expect(purpose).to_be_focused()
        expect(purpose).to_have_value("初回の目的")
        expect(purpose).to_be_in_viewport(ratio=0.8)
        expect(rejection, "[reapply-reason-in-view]").to_be_in_viewport(ratio=0.8)
        form_box = page.locator(".application-fields").bounding_box()
        reason_box = rejection.bounding_box()
        assert form_box and reason_box
        if width == 1440:
            assert (
                form_box["x"] + form_box["width"] <= reason_box["x"]
                and form_box["y"] <= reason_box["y"] < form_box["y"] + form_box["height"]
            ), "[reapply-reason-side]"
        else:
            assert reason_box["y"] + reason_box["height"] <= form_box["y"], "[reapply-reason-above]"
        assert rejection.evaluate("""el => {
            const range = document.createRange();
            range.selectNodeContents(el);
            const rects = [...range.getClientRects()];
            return rects.length > 0 && rects.every(r => r.left >= 0 && r.right <= innerWidth);
        }"""), "[reapply-reason-width]"
        assert page.evaluate("document.documentElement.scrollWidth === innerWidth && scrollX === 0")
        capture(page, f"reapply-input-{mode}", "入力欄に戻っても、前回の却下理由を読める")
    theme.select_option(initial_mode)
    page.locator("#reason").fill("棚卸対象は倉庫在庫")
    page.get_by_role("button", name="申請する", exact=True).click()
    listing = page.get_by_role("table", name="自分の申請")
    expect(listing).to_contain_text("棚卸対象は倉庫在庫")
    expect(listing).to_contain_text("承認待ち")
    assert api.post(url + "/requests", headers=user, json=form).status_code == 409


@pytest.mark.parametrize(
    ("width", "mode"),
    [
        pytest.param(
            1440,
            "light",
            id="desktop-light",
            marks=pytest.mark.case_detail("通常幅の明色で再同意する。"),
        ),
        pytest.param(
            1440, "dark", id="desktop-dark", marks=pytest.mark.case_detail("通常幅の暗色で再同意する。")
        ),
        pytest.param(
            390, "light", id="mobile-light", marks=pytest.mark.case_detail("390pxの明色で再同意する。")
        ),
        pytest.param(
            390, "dark", id="mobile-dark", marks=pytest.mark.case_detail("390pxの暗色で再同意する。")
        ),
    ],
)
def test_project_reapplication_requires_fresh_consent(
    portal_session: PortalSession, width: int, mode: str
) -> None:
    """却下されたプロジェクト申請は、最新版への同意後だけ一度送信して同じ申請を更新する。"""
    api, page, capture = portal_session
    owner, user = headers(api, "provider"), headers(api, "consumer")
    old_terms = "試験用の初版規約"
    product = {**FORM, "offers": {"sandbox": {"route": "provider", "terms": old_terms}}}
    url, _ = publish(api, owner, product)
    asset = api.get(url, headers=user).raise_for_status().json()
    initial = asset["offers"]["sandbox"]["version"]
    shared = {
        "project": "finance",
        "environment": "sandbox",
        "reason": "在庫の検証",
        "terms_accepted": True,
        "offer_version": initial,
    }
    original = api.post(url + "/requests", headers=user, json=shared).raise_for_status().json()
    rejected = (
        api.post(
            "/api/requests/" + original["id"],
            headers=owner,
            json={"action": "reject", "reason": "改訂後の条件を確認", "revision": original["revision"]},
        )
        .raise_for_status()
        .json()
    )
    assert rejected["status"] == "rejected" and rejected["id"] == original["id"]
    terms = "改訂版：合成データに限る"
    product["offers"]["sandbox"]["terms"] = terms
    api.put(url, headers=owner, params={"revision": asset["revision"]}, json=product).raise_for_status()
    publish_asset(api, url, owner).raise_for_status()
    offer = api.get(url, headers=user).raise_for_status().json()["offers"]["sandbox"]
    current = offer["version"]
    assert current != initial and offer["terms"] == terms

    page.set_viewport_size({"width": width, "height": 850})
    open_portal(api, page, "利用チーム")
    page.get_by_label("表示モード").select_option(mode)
    expect(page.locator("html")).to_have_attribute("data-mode", mode)
    navigate(page, "自分の申請")
    listing = page.get_by_role("table", name="自分の申請")
    row = listing.get_by_role("row").filter(has_text=shared["reason"])
    expect(row.get_by_text("却下", exact=True)).to_be_visible()
    row.get_by_role("link", name="内容を修正して再申請").click()
    expect(page.get_by_text("前回の却下理由　改訂後の条件を確認")).to_be_visible()
    expect(page.locator("#application-summary-product")).to_have_text(product["name"])
    expect(page.locator("#project")).to_have_value(shared["project"])
    expect(page.locator("#grant-kind")).to_have_value("project")
    expect(page.locator("#environment")).to_have_value(shared["environment"])
    expect(page.locator("#reason")).to_have_value(shared["reason"])
    expect(page.get_by_text(terms, exact=True)).to_be_visible()
    expect(page.get_by_text(old_terms, exact=True)).to_have_count(0)

    endpoint = url + "/requests"
    sent = []
    page.on(
        "request",
        lambda req: (
            sent.append(req.post_data_json)
            if req.method == "POST" and urlsplit(req.url).path == endpoint
            else None
        ),
    )
    consent = page.get_by_label("基本版（検証）の利用規約に同意する")
    expect(consent).not_to_be_checked()
    submit = page.get_by_role("button", name="申請する", exact=True)
    submit.click()
    expect(consent).to_have_attribute("aria-invalid", "true")
    expect(page.locator("#app")).not_to_have_attribute("aria-busy", "true")
    assert not sent, "[reapply-without-consent] 最新規約に同意するまでは申請を送らない"
    before = api.get("/api/requests", headers=user).raise_for_status().json()
    assert [(r["id"], r["status"], r["revision"]) for r in before] == [
        (rejected["id"], "rejected", rejected["revision"])
    ]
    capture(page, "reapply-consent", "改訂規約への同意がなく、送信せずに入力欄へ戻った状態")

    consent.check()
    with page.expect_response(
        lambda res: urlsplit(res.url).path == endpoint and res.request.method == "POST"
    ) as saved:
        submit.click()
    assert saved.value.status == 201
    expect(row.get_by_text("承認待ち", exact=True)).to_be_visible()
    expect(page.locator("#app")).not_to_have_attribute("aria-busy", "true")
    assert len(sent) == 1 and sent[0]["offer_version"] == current and sent[0]["terms_accepted"] is True
    result = saved.value.json()
    assert (result["id"], result["status"], result["revision"]) == (
        rejected["id"],
        "pending",
        rejected["revision"] + 1,
    )
    after = api.get("/api/requests", headers=user).raise_for_status().json()
    assert [r["id"] for r in after] == [rejected["id"]]
    record = after[0]
    assert (
        record["status"],
        record["revision"],
        record["asset_id"],
        record["project"],
        record["environment"],
    ) == ("pending", result["revision"], asset["id"], shared["project"], shared["environment"])
    assert record["reason"] == shared["reason"] and record["subject"] is None
    assert record["applicant"] == original["applicant"]
    evidence = record["application"]
    assert (
        evidence["version"] == current
        and evidence["terms"] == terms
        and evidence["terms_accepted"] is True
    )
    capture(page, "reapply-accepted", "最新規約へ同意し、同じ申請が承認待ちになった状態")


def test_application_status_by_target(portal_session: PortalSession) -> None:
    """承認待ちの共有申請は詳細と直接URLで再提出できず、環境・対象を切り替えると申請できる。"""
    api, page, capture = portal_session
    owner, user = headers(api, "provider"), headers(api, "consumer")
    url, asset = publish(api, owner, FORM)
    api.post(
        url + "/requests",
        headers=user,
        json={"project": "finance", "environment": "sandbox", "reason": "月末の棚卸し"},
    ).raise_for_status()
    open_portal(api, page, "利用チーム")
    base = str(api.base_url).rstrip("/") + "/#/"
    page.goto(base + "api/" + asset["id"])
    expect(page.get_by_text("finance · 検証 · 承認待ち")).to_be_visible()
    expect(page.get_by_role("link", name="利用申請へ進む", exact=True)).to_have_count(0)
    expect(page.get_by_role("link", name="検証の利用申請", exact=True)).to_have_count(0)
    expect(page.get_by_role("link", name="別の環境・申請対象を選ぶ")).to_be_visible()
    page.goto(base + "apply/" + asset["id"] + "?env=sandbox")
    submit = page.get_by_role("button", name="申請する", exact=True)
    expect(page.get_by_text("承認待ち", exact=True)).to_be_visible()
    expect(submit).to_be_hidden()
    capture(page, "application-pending", "承認待ちの対象には申請の状態と確認先を表示")
    page.locator("#environment").select_option("production")
    expect(submit).to_be_visible()
    page.locator("#environment").select_option("sandbox")
    expect(submit).to_be_hidden()
    choose_view(page, "grant-kind", "personal")
    expect(submit).to_be_visible()
    choose_view(page, "grant-kind", "project")
    expect(submit).to_be_hidden()
    page.locator("#project").select_option(label="個人ワークスペース")
    expect(page.locator("#grant-kind")).to_have_value("personal")
    expect(submit).to_be_visible()


@pytest.mark.parametrize(
    ("role", "selection", "environment"),
    [
        pytest.param(
            "consumer",
            "project",
            "sandbox",
            id="project",
            marks=pytest.mark.case_detail("所属プロジェクト全員で検証を申請する"),
        ),
        pytest.param(
            "consumer",
            "personal",
            "production",
            id="personal-on-team",
            marks=pytest.mark.case_detail("所属プロジェクトで本人が本番を申請する"),
        ),
        pytest.param(
            "auditor",
            "personal",
            "sandbox",
            id="personal-workspace",
            marks=pytest.mark.case_detail("所属がなければ個人ワークスペースで申請する"),
        ),
    ],
)
def test_submit_selected_application_target(
    portal_session: PortalSession, role: str, selection: str, environment: str
) -> None:
    """選んだ環境と共同・個人の別を、実際に保存された申請と一覧で照合する。"""
    api, page, capture = portal_session
    _, asset = publish(api, headers(api, "provider"), FORM)
    user = headers(api, role)
    me = api.get("/api/me", headers=user).raise_for_status().json()
    base = str(api.base_url).rstrip("/")
    if role == "auditor":
        page.goto(base)
        restore_cognito_session(page, base, user["Authorization"].split(" ", 1)[1])
    else:
        open_portal(api, page, "利用チーム")
    page.goto(f"{base}/#/api/{asset['id']}")
    page.get_by_role("link", name="利用申請へ進む", exact=True).click()

    project = page.locator("#project")
    target = page.locator("#grant-kind")
    project_id = me["personal_project"] if role == "auditor" else "finance"
    if role == "auditor":
        assert set(me["projects"]) <= {project_id}
        expect(project).to_have_value(project_id)
        expect(project.locator("option")).to_have_text(["個人ワークスペース"])
        expect(target).to_be_disabled()
        expect(target, "[application-personal-workspace-default]").to_have_value("personal")
    else:
        project.select_option(project_id)
        expect(target).to_be_enabled()
        choose_view(page, "grant-kind", selection)
    page.locator("#environment").select_option(environment)
    purpose = page.locator("#reason")
    purpose.fill("在庫の件数を確認する")
    capture(page, "application-target", "利用プロジェクト・申請対象・環境を確認した画面")
    with page.expect_response(
        lambda res: res.url.endswith("/requests") and res.request.method == "POST"
    ) as saved:
        page.get_by_role("button", name="申請する", exact=True).click()
    assert saved.value.status == 201
    row = saved.value.json()
    assert (row["project"], row["subject"], row["environment"]) == (
        project_id,
        me["subject"] if selection == "personal" else None,
        environment,
    )
    visible = page.get_by_role("row").filter(has_text="在庫の件数を確認する")
    expect(visible).to_contain_text("個人申請" if selection == "personal" else "プロジェクト申請")
    expect(visible).to_contain_text("検証" if environment == "sandbox" else "本番")
    capture(page, "saved-application-target", "申請結果に保存された対象と環境")


def test_applicant_reads_both_decision_reasons(portal_session: PortalSession) -> None:
    """本番・検証の二つの申請について、記録された承認・却下理由を申請者の一覧で区別できる。"""
    api, page, capture = portal_session
    owner, user = headers(api, "provider"), headers(api, "consumer")
    url, _ = publish(api, owner, FORM)
    scenarios = (
        ("sandbox", "棚卸しを試す", "reject", "却下", "対象の倉庫を記載してください"),
        ("production", "月末の倉庫在庫を確認する", "approve", "利用中", "月末の用途を確認しました"),
    )
    for env, purpose, decision, _, reason in scenarios:
        row = (
            api.post(
                url + "/requests",
                headers=user,
                json={"project": "finance", "environment": env, "reason": purpose},
            )
            .raise_for_status()
            .json()
        )
        result = (
            api.post(
                "/api/requests/" + row["id"],
                headers=owner,
                json={"action": decision, "reason": reason, "revision": row["revision"]},
            )
            .raise_for_status()
            .json()
        )
        assert result["status"] == {"reject": "rejected", "approve": "approved"}[decision]
    listed = api.get("/api/requests", headers=user).raise_for_status().json()
    assert {row["environment"]: row["decision_reason"] for row in listed} == {
        env: reason for env, _, _, _, reason in scenarios
    }
    open_portal(api, page, "利用チーム")
    navigate(page, "自分の申請")
    for _, purpose, _, status, reason in scenarios:
        row = page.get_by_role("row").filter(has_text=f"利用目的　{purpose}")
        expect(row.get_by_text(status, exact=True)).to_be_visible()
        expect(
            row.get_by_text(f"判断理由　{reason}", exact=True),
            "[application-decision-reason-visible]",
        ).to_be_visible()
    capture(page, "application-decision-reasons", "申請者が承認理由と却下理由を自分の申請で読む画面")


@pytest.mark.parametrize(
    ("width", "mode"),
    [
        pytest.param(
            1440, "light", id="desktop-light", marks=pytest.mark.case_detail("通常幅の明色で確認する。")
        ),
        pytest.param(
            1440, "dark", id="desktop-dark", marks=pytest.mark.case_detail("通常幅の暗色で確認する。")
        ),
        pytest.param(
            390, "light", id="mobile-light", marks=pytest.mark.case_detail("390pxの明色で確認する。")
        ),
        pytest.param(
            390, "dark", id="mobile-dark", marks=pytest.mark.case_detail("390pxの暗色で確認する。")
        ),
    ],
)
def test_stale_reapplication_after_another_session(
    portal_session: PortalSession, width: int, mode: str
) -> None:
    """別セッションが再申請したら、古い却下行のリンクからは再開も送信もできない。"""
    api, stale, capture = portal_session
    owner, user = headers(api, "provider"), headers(api, "consumer")
    product, _ = publish(api, owner, FORM)
    endpoint = product + "/requests"
    form = {"project": "finance", "environment": "sandbox", "reason": "利用用途を確認する"}
    first = api.post(endpoint, headers=user, json=form).raise_for_status().json()
    other = (
        api.post(
            endpoint,
            headers=user,
            json={**form, "personal": True, "reason": "個人の別申請"},
        )
        .raise_for_status()
        .json()
    )
    rejection = "用途の対象を補足してください"
    rejected = (
        api.post(
            "/api/requests/" + first["id"],
            headers=owner,
            json={"action": "reject", "reason": rejection, "revision": first["revision"]},
        )
        .raise_for_status()
        .json()
    )
    assert rejected["id"] == first["id"] and rejected["status"] == "rejected"

    stale.set_viewport_size({"width": width, "height": 850})
    open_portal(api, stale, "利用チーム")
    stale.get_by_label("表示モード").select_option(mode)
    expect(stale.locator("html")).to_have_attribute("data-mode", mode)
    navigate(stale, "自分の申請")
    listing = stale.get_by_role("table", name="自分の申請")
    previous_row = listing.get_by_role("row").filter(has_text=form["reason"])
    expect(previous_row.get_by_text("却下", exact=True)).to_be_visible()
    link = previous_row.get_by_role("link", name="内容を修正して再申請")
    expect(link).to_be_visible()
    saved_route = urlsplit(urlsplit(link.get_attribute("href") or "").fragment)
    assert saved_route.path == "/apply/" + first["asset_id"]
    assert parse_qs(saved_route.query) == {"reapply": [first["id"]]}
    capture(stale, "reapply-stale-before", "古い画面に残った却下行と再申請の入口")

    def saved_rows():
        """対象・別申請の確定値だけでなく、表示操作で一覧に追加がないことも照合する。"""
        return {
            item["id"]: item for item in api.get("/api/requests", headers=user).raise_for_status().json()
        }

    unrelated_before = saved_rows()[other["id"]]
    browser = stale.context.browser
    assert browser is not None
    device = browser.new_context(timezone_id="Asia/Tokyo")
    try:
        current = device.new_page()
        open_portal(api, current, "利用チーム")
        navigate(current, "自分の申請")
        current.get_by_role("row").filter(has_text=form["reason"]).get_by_role(
            "link", name="内容を修正して再申請"
        ).click()
        expect(current.get_by_text("前回の却下理由　" + rejection, exact=True)).to_be_visible()
        purpose = "合成倉庫の月次棚卸に利用する"
        current.locator("#reason").fill(purpose)
        with current.expect_response(
            lambda res: urlsplit(res.url).path == endpoint and res.request.method == "POST"
        ) as saved:
            current.get_by_role("button", name="申請する", exact=True).click()
        assert saved.value.status == 201
        row = saved.value.json()
        assert (row["id"], row["status"], row["revision"], row["reason"]) == (
            rejected["id"],
            "pending",
            rejected["revision"] + 1,
            purpose,
        )
        expect(current.get_by_role("row").filter(has_text=purpose)).to_contain_text("承認待ち")
    finally:
        device.close()

    before = saved_rows()
    assert set(before) == {first["id"], other["id"]}
    assert before[other["id"]] == unrelated_before
    writes = []

    def record(request):
        """古い画面から業務データを書き込む通信だけを記録する。"""
        if urlsplit(request.url).path.startswith("/api/") and request.method in {
            "POST",
            "PUT",
            "PATCH",
            "DELETE",
        }:
            writes.append(request.method)

    stale.on("request", record)
    link.click()
    message = "申請状態または利用条件が変わったため、この申請を再開できません。"
    expect(stale.get_by_text(message, exact=True), "[reapply-stale-state-visible]").to_be_visible()
    expect(stale.get_by_role("button", name="申請する", exact=True)).to_have_count(0)
    expect(stale.locator("#reason")).to_have_count(0)
    expect(stale.get_by_text("前回の却下理由", exact=False)).to_have_count(0)
    capture(stale, "reapply-stale-blocked", "別の画面で処理済みのため、古い申請を再開できない")
    navigate(stale, "自分の申請")
    updated = listing.get_by_role("row").filter(has_text=purpose)
    expect(updated.get_by_text("承認待ち", exact=True)).to_be_visible()
    expect(updated.get_by_role("link", name="内容を修正して再申請")).to_have_count(0)
    expect(listing.get_by_role("row").filter(has_text="個人の別申請")).to_contain_text("承認待ち")
    assert not writes and saved_rows() == before, "[reapply-stale-no-write]"
    capture(stale, "reapply-stale-current", "送り直さず、元の申請と別申請の最新状態を確認")
