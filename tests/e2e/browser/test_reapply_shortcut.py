"""本人が却下理由を参照しながら行う再申請の操作数を検証する。"""

import pytest
from playwright.sync_api import expect

from tests.e2e.browser.test_requirement_flows import PortalSession, open_portal, portal_session, publish
from tests.support.catalog import FORM, headers, publish_asset
from tests.support.catalog_journey import navigate, restore_cognito_session

__all__ = ["portal_session"]


@pytest.mark.parametrize(
    "width",
    [
        pytest.param(1440, id="desktop", marks=pytest.mark.case_detail("PCで再申請する")),
        pytest.param(390, id="mobile", marks=pytest.mark.case_detail("スマートフォンで再申請する")),
    ],
)
def test_reapply_shortcut(portal_session: PortalSession, width: int) -> None:
    """本人は却下行から3操作で個人申請を再提出でき、規約改訂後の共有再申請には再同意が必要。"""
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

    # 規約がある場合は、前回の同意を引き継がず、改訂版を確認してから再申請する。
    asset = api.get(url, headers=user).raise_for_status().json()
    initial = asset["offers"]["sandbox"]["version"]
    shared = {
        "project": "finance",
        "environment": "sandbox",
        "reason": "在庫の検証",
        "terms_accepted": True,
        "offer_version": initial,
    }
    rejected = api.post(url + "/requests", headers=user, json=shared).raise_for_status().json()
    api.post(
        "/api/requests/" + rejected["id"],
        headers=owner,
        json={"action": "reject", "reason": "改訂後の条件を確認", "revision": rejected["revision"]},
    ).raise_for_status()
    terms = "改訂版：合成データに限る"
    product["offers"]["sandbox"]["terms"] = terms
    api.put(url, headers=owner, params={"revision": asset["revision"]}, json=product).raise_for_status()
    publish_asset(api, url, owner).raise_for_status()
    current = api.get(url, headers=user).raise_for_status().json()["offers"]["sandbox"]["version"]
    assert current != initial
    page.goto(str(api.base_url).rstrip("/") + "/#/api/" + asset["id"])
    expect(page.get_by_role("heading", name=product["name"], exact=True).first).to_be_visible()
    navigate(page, "自分の申請")
    page.get_by_role("row").filter(has_text="在庫の検証").get_by_role(
        "link", name="内容を修正して再申請"
    ).click()
    expect(page.get_by_text("前回の却下理由　改訂後の条件を確認")).to_be_visible()
    expect(page.locator("#application-summary-product")).to_have_text(product["name"])
    expect(page.locator("#project")).to_have_value("finance")
    expect(page.locator("#grant-kind")).to_have_value("project")
    expect(page.locator("#environment")).to_have_value("sandbox")
    expect(page.locator("#reason")).to_have_value("在庫の検証")
    expect(page.get_by_text(terms, exact=True)).to_be_visible()
    consent = page.get_by_label("基本版（検証）の利用規約に同意する")
    expect(consent).not_to_be_checked()
    submit = page.get_by_role("button", name="申請する", exact=True)
    submit.click()
    expect(consent).to_have_attribute("aria-invalid", "true")
    capture(page, "reapply-consent", "改訂された規約への同意が必要な再申請")
    consent.check()
    with page.expect_response(
        lambda res: res.url.endswith(url + "/requests") and res.request.method == "POST"
    ) as saved:
        submit.click()
    assert saved.value.status == 201
    result = saved.value.json()
    assert result["status"] == "pending" and result["id"] == rejected["id"]
    evidence = result["application"]
    assert evidence["version"] == current and evidence["terms"] == terms and evidence["terms_accepted"]
    expect(listing.get_by_role("row").filter(has_text="在庫の検証")).to_contain_text("承認待ち")
    capture(page, "reapply-accepted", "改訂した規約に同意した再申請の受付結果")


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
    page.locator("#grant-kind").select_option("personal")
    expect(submit).to_be_visible()
    page.locator("#grant-kind").select_option("project")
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
        target.select_option(selection)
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
