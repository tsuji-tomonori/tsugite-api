"""カタログのタグ登録と、閲覧範囲内での完全一致検索を確認する。"""

from tests.support.catalog import FORM, approved, headers, publish_asset


def test_catalog_tag_selection(portal):
    """登録・編集したタグで検索でき、候補と件数には閲覧できる商品だけが反映される。"""
    owner, user = headers(portal, "provider"), headers(portal, "consumer")

    def register(slug, tags):
        return (
            portal.post("/api/apis", headers=owner, json={**FORM, "slug": slug, "tags": tags})
            .raise_for_status()
            .json()
        )

    def page(**params):
        return portal.get("/api/catalog-page", headers=user, params=params).raise_for_status().json()

    item = register("tagged-stock", [" 物流 ", "物流", "棚卸"])
    address = "/api/apis/" + item["id"]
    assert item["tags"] == ["物流", "棚卸"]
    publish_asset(portal, address, owner).raise_for_status()
    other = register("other-stock", ["物流管理"])
    publish_asset(portal, "/api/apis/" + other["id"], owner).raise_for_status()
    register("unlisted", ["未掲載のタグ"])
    result = page(tag="物流", environment="sandbox", q="在庫", page=50)
    assert result["total"] == result["page"] == 1
    assert [row["id"] for row in result["items"]] == [item["id"]]
    assert set(result["available_tags"]) == {"物流", "物流管理", "棚卸"}
    assert page(tag="物流", environment="staging")["total"] == 0
    assert page(tag="未掲載のタグ")["total"] == 0
    listed = portal.get("/api/apis", headers=user, params={"tag": "棚卸"}).raise_for_status().json()
    assert [row["id"] for row in listed] == [item["id"]]

    def edit(**changes):
        current = portal.get(address, headers=owner).raise_for_status().json()
        return (
            portal.put(
                address,
                headers=owner,
                params={"revision": current["revision"]},
                json={**FORM, "slug": current["slug"], **changes},
            )
            .raise_for_status()
            .json()
        )

    assert edit()["tags"] == ["物流", "棚卸"]
    assert edit(tags=["入出庫"])["published"]
    assert page(tag="入出庫")["total"] == 1
    assert page(tag="物流")["total"] == 0
    assert edit(tags=[])["tags"] == []
    assert page(tag="入出庫")["total"] == 0


def test_invalid_catalog_tags(portal):
    """空白だけのタグ、区切り文字、文字数や件数の上限超過を登録時に拒否する。"""
    owner = headers(portal, "provider")
    for tags in (["  "], ["在庫、物流"], ["a" * 41], [str(i) for i in range(21)]):
        assert portal.post("/api/apis", headers=owner, json={**FORM, "tags": tags}).status_code == 422


def test_owner_sees_counts_for_edit(portal):
    """提供者には利用者が取得した利用権の件数が表示され、一般利用者には集計を返さない。"""
    owner, user = headers(portal, "provider"), headers(portal, "consumer")
    _, url, _ = approved(portal, owner, user)
    assert portal.get(url, headers=owner).raise_for_status().json()["access_counts"] == {
        "sandbox": {"approved": 1}
    }
    assert portal.get(url, headers=user).raise_for_status().json()["access_counts"] == {}
