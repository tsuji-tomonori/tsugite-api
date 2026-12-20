"""提出済みの公開申請が必要な並列承認を待つことを確かめる。"""

from playwright.sync_api import expect

from tests.e2e.browser.test_publication_policy_snapshot import approve_publication, submit_publication
from tests.e2e.browser.test_requirement_flows import PortalSession, open_portal, portal_session
from tests.support.catalog import headers
from tests.support.catalog_journey import navigate

__all__ = ["portal_session"]


def test_publication_waits_for_required_reviewers(portal_session: PortalSession) -> None:
    """別々の二段階を承認すると後続が開き、条件対象外の段階は待たずに公開できる。"""
    api, provider_page, capture = portal_session
    admin, owner = (headers(api, role) for role in ("admin", "provider"))
    policy = "/api/publication-policy"
    initial = api.get(policy, headers=admin).raise_for_status().json()
    api.post(
        "/api/members",
        headers=admin,
        json={"email": "another@example.test", "full_name": "試験 次郎", "project": "finance"},
    ).raise_for_status()
    flow = [
        {"reviewer": "admin", "after": []},
        {
            "reviewer": "member/finance",
            "after": [],
            "when": {"field": "environment", "value": "sandbox", "matches": True},
        },
        {
            "reviewer": "person/auditor",
            "after": [],
            "when": {"field": "environment", "value": "sandbox", "matches": False},
        },
        {"reviewer": "admin", "after": [0, 1, 2]},
    ]
    api.put(
        policy, headers=admin, json={"revision": initial["revision"], "flow": flow}
    ).raise_for_status()
    name = "並列審査の試験商品"
    path = submit_publication(api, owner, name, "parallel-publication")
    current = api.get(policy, headers=admin).raise_for_status().json()
    api.put(
        policy,
        headers=admin,
        json={"revision": current["revision"], "steps": ["admin"]},
    ).raise_for_status()
    following = submit_publication(api, owner, "次の審査設定の試験商品", "after-parallel-publication")
    assert api.get(following, headers=owner).raise_for_status().json()["publication_steps"] == ["admin"]

    open_portal(api, provider_page, "提供チーム")
    navigate(provider_page, "提供するAPI")
    provider_page.get_by_role("link", name=name, exact=True).click()
    first = provider_page.get_by_text("管理者（承認待ち）", exact=True)
    waiting = provider_page.get_by_text("管理者（未到達）", exact=True)
    skipped = provider_page.locator("ol").filter(has=waiting).get_by_role("listitem").nth(2)
    expect(first).to_be_visible()
    expect(waiting, "[publication-join-not-ready]").to_be_visible()
    expect(skipped).to_contain_text("（条件対象外）")
    expect(provider_page.get_by_role("button", name="公開申請を承認")).to_have_count(0)
    capture(provider_page, "publication-join-waiting", "旧経路の必要な並列審査と条件対象外を区別")

    browser = provider_page.context.browser
    assert browser is not None
    admin_page, member_page = browser.new_page(), browser.new_page()
    try:
        open_portal(api, admin_page, "管理者")
        open_portal(api, member_page, "利用チーム")
        approve_publication(member_page, name, "部署用の仕様を確認")
        provider_page.reload()
        expect(waiting).to_be_visible(timeout=30_000)
        after_member = api.get(path, headers=owner).raise_for_status().json()
        assert [n["state"] for n in after_member["publication_nodes"]] == [
            "ready",
            "approved",
            "skipped",
            "waiting",
        ]
        assert not after_member["published"]

        navigate(admin_page, "届いた申請")
        admin_page.get_by_role("link", name=name, exact=True).click()
        reviewer = admin_page.get_by_role("region", name="タスク詳細")
        expect(reviewer.get_by_text("第1段階　管理者", exact=True)).to_be_visible()
        expect(reviewer.get_by_text("管理者（未到達）", exact=True)).to_be_visible()
        expect(reviewer.get_by_text("管理者（承認待ち）", exact=True)).to_be_visible()
        expect(reviewer.get_by_role("button", name="この段階を承認")).to_have_count(1)
        expect(reviewer.get_by_text("第4段階　管理者", exact=True)).to_have_count(0)
        capture(admin_page, "publication-join-admin-pending", "最初の審査では最終段階は未到達")
        approve_publication(admin_page, name, "公開規約を確認")
        provider_page.reload()
        expect(first).to_be_visible(timeout=30_000)
        expect(waiting).to_have_count(0)
        after_both = api.get(path, headers=owner).raise_for_status().json()
        assert [n["state"] for n in after_both["publication_nodes"]] == [
            "approved",
            "approved",
            "skipped",
            "ready",
        ]
        assert not after_both["published"]
        capture(provider_page, "publication-join-ready", "二つが承認済みになり最終確認が開いた")

        navigate(admin_page, "届いた申請")
        admin_page.get_by_role("link", name=name, exact=True).click()
        expect(reviewer.get_by_text("第4段階　管理者", exact=True)).to_be_visible()
        expect(reviewer.get_by_text("管理者（承認済み）", exact=True)).to_be_visible()
        expect(reviewer.get_by_text("管理者（承認待ち）", exact=True)).to_be_visible()
        expect(reviewer.get_by_text("管理者（未到達）", exact=True)).to_have_count(0)
        capture(admin_page, "publication-join-admin-final", "確定前に済んだ審査と残る最終段階を表示")
        approve_publication(admin_page, name, "最終確認を完了")
        done = api.get(path, headers=owner).raise_for_status().json()
        assert done["published"] and [release["number"] for release in done["releases"]] == [1]
        provider_page.reload()
        expect(provider_page.get_by_role("button", name="掲載を取り下げる")).to_be_visible(
            timeout=30_000
        )
        capture(provider_page, "publication-join-complete", "必要な段階の完了後に公開した第1版")
    finally:
        admin_page.close()
        member_page.close()
