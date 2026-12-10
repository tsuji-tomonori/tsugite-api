"""カタログのタグ登録と、閲覧範囲内での完全一致検索を確認する。"""

import yaml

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
    key, url, _ = approved(portal, owner, user)
    assert portal.get("/api/catalog-page", headers=user).raise_for_status().json()["statuses"] == {
        key: ["approved"]
    }
    assert (
        portal.get("/api/catalog-page", headers=owner, params={"inventory": True})
        .raise_for_status()
        .json()["statuses"]
        == {}
    )
    assert portal.get(url, headers=owner).raise_for_status().json()["access_counts"] == {
        "sandbox": {"approved": 1}
    }
    assert portal.get(url, headers=user).raise_for_status().json()["access_counts"] == {}


def test_classification_metadata(portal):
    """管理者が定義を更新でき、古い版、重複名、不正な定義を拒否する。"""
    admin, user = headers(portal, "admin"), headers(portal, "consumer")
    url = "/api/workspace/product-tags"
    settings = portal.get("/api/workspace", headers=admin).raise_for_status().json()["product_tags"]
    assert "在庫" in settings["definitions"] and settings["revision"] == 0
    assert portal.get("/api/workspace", headers=user).json()["product_tags"] == settings
    assert portal.put(url, headers=user, json=settings).status_code == 403
    assert portal.put(url, headers=admin, json=settings).raise_for_status().json()["revision"] == 1
    assert portal.put(url, headers=admin, json=settings).status_code == 409
    for definitions in ({" ": "注文"}, {"配送": ""}, {"A": "a", " A ": "b"}, {"配送｜在庫": "荷物"}):
        assert (
            portal.put(url, headers=admin, json={"revision": 1, "definitions": definitions}).status_code
            == 422
        )
    assert (
        portal.put(url, headers=admin, json={"revision": 1, "definitions": {}})
        .raise_for_status()
        .json()["definitions"]
        == {}
    )


def test_classifier_input_fields():
    """商品名、説明、OpenAPIのタイトルと内部参照先の操作から独立した分類を学習する。"""
    from app.core.product_tags import classify

    spec = {
        "info": {"title": "顧客"},
        "paths": {"/v1": {"$ref": "#/components/pathItems/one"}},
        "components": {"pathItems": {"one": {"get": {"operationId": "quoteCurrency"}}}},
    }
    definitions = {
        "人事": "従業員",
        "在庫": "棚卸",
        "顧客": "得意先",
        "為替": "currency",
        "請求": "売掛",
    }
    assert set(classify("従業員", "棚卸", spec, definitions)) == {"人事", "在庫", "顧客", "為替"}
    assert classify("従業員", "棚卸", spec, {"配送": "配達"}) == []


def test_default_dictionary_on_sample_products():
    """既存商品の業務分類を確認し、共通のヘルスチェックによる営業日の誤分類を検出する。"""
    from app.core.product_tags import DEFAULT_DEFINITIONS, classify
    from sample_api.main import PRODUCTS

    expected = {
        "bundle-recipes": "販売",
        "business-calendar": "営業日",
        "count-variances": "在庫",
        "counter-holds": "販売",
        "emergency-dispatch": "保守",
        "exchange-rates": "為替",
        "library-loans": "図書",
        "meeting-rooms": "施設",
        "museum-collection": "文化財",
        "packing-cartons": "物流",
        "parcel-tracking": "配送",
        "pick-waves": "物流",
        "power-meters": "エネルギー",
        "presale-quotas": "販売",
        "purchase-orders": "発注",
        "rail-services": "交通",
        "receipt-inspections": "物流",
        "return-grading": "返品・交換",
        "service-intervals": "保守",
        "shelf-replenishment": "物流",
        "store-directory": "店舗",
        "warehouse-stock": "在庫",
        "weather-stations": "気象",
        "web-assortments": "販売",
    }
    for slug, label in expected.items():
        spec = PRODUCTS[slug].openapi()
        tags = classify(spec["info"]["title"], spec["info"]["description"], spec, DEFAULT_DEFINITIONS)
        assert label in tags, (slug, tags)
        assert ("営業日" in tags) == (slug == "business-calendar")


def test_tag_policy_keeps_existing_labels(portal):
    """辞書限定後も既存のタグは保持でき、辞書内のタグと空欄を新規商品に指定できる。"""
    admin, owner = headers(portal, "admin"), headers(portal, "provider")
    item = (
        portal.post("/api/apis", headers=owner, json={**FORM, "tags": ["既存"]})
        .raise_for_status()
        .json()
    )
    policy = {"definitions": {"在庫": "棚卸"}, "allow_custom": False}
    settings = (
        portal.put("/api/workspace/product-tags", headers=admin, json=policy).raise_for_status().json()
    )
    settings.pop("allow_custom")
    assert (
        not portal.put("/api/workspace/product-tags", headers=admin, json=settings)
        .raise_for_status()
        .json()["allow_custom"]
    )
    edited = (
        portal.put(
            "/api/apis/" + item["id"],
            headers=owner,
            params={"revision": item["revision"]},
            json={**FORM, "tags": ["既存", "在庫"]},
        )
        .raise_for_status()
        .json()
    )
    assert edited["tags"] == ["既存", "在庫"]
    for slug, tags in (("known", ["在庫"]), ("automatic", [])):
        assert (
            portal.post(
                "/api/apis", headers=owner, json={**FORM, "slug": slug, "tags": tags}
            ).status_code
            == 201
        )


def test_tag_preview(portal):
    """未登録のAPIでも一項目から分類でき、分類は提供者に限り、カタログを書き換えない。"""
    owner = headers(portal, "provider")
    url = "/api/tag-preview"
    for body in (
        {"name": "在庫"},
        {"summary": "棚卸"},
        {"source": yaml.safe_dump(FORM["spec"], allow_unicode=True)},
    ):
        assert "在庫" in portal.post(url, headers=owner, json=body).raise_for_status().json()["tags"]
    for body in ({}, {"name": "zzzzzz"}):
        assert portal.post(url, headers=owner, json=body).raise_for_status().json() == {"tags": []}
    assert portal.post(url, headers=owner, json={"source": "["}).status_code == 422
    assert portal.post(url, headers=headers(portal, "auditor"), json={}).status_code == 403
    assert portal.get("/api/apis", headers=owner).raise_for_status().json() == []


def test_catalog_page_transfer(portal, record_property):
    """末尾の取得でもSQL回数は一定で、応答と更新日の集計は指定ページの商品に限られる。"""
    from sqlalchemy import event
    from tsugite_db.session import engine

    owner = headers(portal, "provider")
    for n in range(52):
        portal.post("/api/apis", headers=owner, json={**FORM, "slug": f"page-{n}"}).raise_for_status()
    database = engine()
    queries = []

    def observe(_conn, _cursor, statement, parameters, _context, _many):
        if statement.lstrip().startswith("SELECT"):
            queries.append((statement, parameters))

    event.listen(database, "before_cursor_execute", observe)
    try:
        counts = []
        for size, page, expected in ((12, 1, 12), (48, 1, 48), (48, 9999, 4)):
            queries.clear()
            response = portal.get(
                "/api/catalog-page",
                headers=owner,
                params={"inventory": True, "size": size, "page": page},
            ).raise_for_status()
            items = response.json()["items"]
            assert len(items) == expected and len(response.content) < 1024 * (expected + 1)
            assert not any("assets.spec" in sql for sql, _ in queries)
            aggregates = [params for sql, params in queries if "max(audit_events.at)" in sql.lower()]
            assert len(aggregates) == 1, "[catalog-page-audit-query-count]"
            target = {"register", "edit", "publish", *(item["id"] for item in items)}
            assert set(aggregates[0]) == target, "[catalog-page-audit-product-scope]"
            assert all(item["updated_at"] and item["sample"] for item in items)
            counts.append(len(queries))
            record_property("measurement", f"商品{len(items)}件、SELECT {len(queries)}回")
        assert len(set(counts)) == 1, f"[catalog-page-query-count] SELECT回数 {counts}"
    finally:
        event.remove(database, "before_cursor_execute", observe)
    assert portal.get("/api/catalog-page", headers=owner, params={"size": 49}).status_code == 422
