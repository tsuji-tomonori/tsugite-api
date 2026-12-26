"""提供者が検証済み定義だけを新しい下書きへ保存する場面を確認する。"""

import json
from urllib.parse import urlsplit

import pytest
import yaml
from playwright.sync_api import Request, expect

from tests.e2e.browser.test_requirement_flows import PortalSession, open_portal, portal_session
from tests.support.catalog import FORM, headers
from tests.support.catalog_journey import navigate
from tests.support.screenshots import capture_image, capture_scene
from tests.support.ui_scenes import DEFAULT_CAPTURE_CASES

__all__ = ["portal_session"]


@pytest.mark.parametrize(
    ("width", "mode"),
    [
        pytest.param(
            390,
            "light",
            id="mobile-light",
            marks=pytest.mark.case_detail("狭幅の明色表示で検証用の定義と接続先を確認する"),
        ),
        pytest.param(
            390,
            "dark",
            id="mobile-dark",
            marks=pytest.mark.case_detail("狭幅の暗色表示で検証用の定義と接続先を確認する"),
        ),
        pytest.param(
            1280,
            "light",
            id="standard-light",
            marks=pytest.mark.case_detail("標準幅の明色表示で検証用の定義と接続先を確認する"),
        ),
        pytest.param(
            1280,
            "dark",
            id="standard-dark",
            marks=pytest.mark.case_detail("標準幅の暗色表示で検証用の定義と接続先を確認する"),
        ),
        pytest.param(
            1440,
            "light",
            id="wide-light",
            marks=pytest.mark.case_detail("通常幅の明色表示で検証用の定義と接続先を確認する"),
        ),
        pytest.param(
            1440,
            "dark",
            id="wide-dark",
            marks=pytest.mark.case_detail("通常幅の暗色表示で検証用の定義と接続先を確認する"),
        ),
    ],
)
def test_chapter10_validated_definition(
    portal_session: PortalSession, request: pytest.FixtureRequest, width: int, mode: str
) -> None:
    """定義の検証後も保存位置を保ち、版・操作・明示例を確認して下書きだけを一度保存する。"""
    api, page, _ = portal_session
    owner = headers(api, "provider")
    old = api.post("/api/apis", headers=owner, json=FORM).raise_for_status().json()
    old_path = "/api/apis/" + old["id"]
    before = api.get(old_path, headers=owner).raise_for_status().json()

    def operation(example: str) -> dict:
        return {
            "parameters": [
                {"name": "warehouse", "in": "query", "schema": {"type": "string"}, "example": example}
            ],
            "responses": {"200": {"description": "確認済み"}},
        }

    spec = {
        "openapi": "3.1.0",
        "info": {"title": "入出庫予定", "version": "1.0.0"},
        "paths": {"/inbound": {"get": operation("east-01")}, "/outbound": {"get": operation("west-02")}},
    }
    page.set_viewport_size({"width": width, "height": 900})
    open_portal(api, page, "提供チーム")
    page.get_by_label("表示モード").select_option(mode)
    expect(page.locator("html")).to_have_attribute("data-mode", mode)
    assert (request.node.callspec.id, width, mode) in DEFAULT_CAPTURE_CASES
    navigate(page, "提供するAPI")
    page.get_by_role("button", name="APIを登録", exact=True).press("Enter")
    page.locator("#name").fill("入出庫予定")
    page.locator("#api-slug").fill("warehouse-plan")
    page.get_by_role("button", name="接続先と仕様", exact=True).press("Enter")
    target = page.locator("#sandbox")
    target.select_option("sample-sandbox")
    writes: list[str] = []

    def observe(outgoing: Request) -> None:
        path = urlsplit(outgoing.url).path
        if outgoing.method in {"POST", "PATCH", "PUT", "DELETE"} and (
            path == "/api/apis" or path.startswith("/api/apis/")
        ):
            writes.append(path)

    page.on("request", observe)
    upload = page.locator("#spec-file")
    editor = page.locator("#spec")
    result = page.get_by_role("region", name="定義の検証結果")

    def choose() -> None:
        upload.set_input_files(
            {
                "name": "stock-plan.json",
                "mimeType": "application/json",
                "buffer": json.dumps(spec).encode(),
            }
        )
        expect(result).to_contain_text("GET /outbound")

    save = page.get_by_role("button", name="下書きを保存", exact=True)

    def save_position() -> list[float]:
        return save.evaluate("""button => {
            const rect = button.getBoundingClientRect();
            return [rect.left + scrollX, rect.top + scrollY];
        }""")

    before_check = save_position()
    choose()
    assert save_position() == pytest.approx(before_check, abs=1), "[registration-save-position]"
    editor.fill("openapi: [")
    expect(result).to_have_count(0)
    editor.blur()
    expect(page.locator("#spec-status")).to_contain_text("YAML")
    expect(result).to_have_count(0)
    assert writes == []
    after = api.get(old_path, headers=owner).raise_for_status().json()
    assert (after["yaml_text"], after["bindings"]) == (before["yaml_text"], before["bindings"])

    choose()
    for text in (
        "stock-plan.json",
        "OpenAPI 3.1.0",
        "操作 2 件",
        "編集用YAMLに変換",
        "GET /inbound",
        "GET /outbound",
        '"east-01"',
        '"west-02"',
    ):
        expect(result).to_contain_text(text)
    assert yaml.safe_load(editor.input_value()) == spec
    expect(target).to_have_value("sample-sandbox")
    editing, summary = editor.bounding_box(), result.bounding_box()
    assert editing and summary
    if width == 390:
        assert editing["y"] + editing["height"] <= summary["y"]
    else:
        assert editing["x"] + editing["width"] <= summary["x"]
    assert writes == []
    capture_image(
        request.node,
        f"publication/{width}-{mode}",
        page,
        "validated-openapi-preview",
        "実検証の操作、入力例、接続先と下書き保存前",
    )
    capture_scene(request.node, page, 444, 22, "provider", result)

    with page.expect_response(
        lambda response: response.request.method == "POST" and urlsplit(response.url).path == "/api/apis"
    ) as created:
        page.get_by_role("button", name="下書きを保存", exact=True).press("Enter")
    assert created.value.status == 201
    row = created.value.json()
    assert row["id"] != old["id"]
    expect(page.get_by_role("button", name="公開申請する", exact=True)).to_be_visible()
    expect(page.get_by_role("button", name="公開申請を取り下げる", exact=True)).to_have_count(0)
    saved = api.get("/api/apis/" + row["id"], headers=owner).raise_for_status().json()
    assert yaml.safe_load(saved["yaml_text"]) == spec
    assert saved["bindings"] == {"sandbox": "sample-sandbox"} and not saved["published"]
    assert writes == ["/api/apis"]
    final = api.get(old_path, headers=owner).raise_for_status().json()
    assert (final["yaml_text"], final["bindings"]) == (before["yaml_text"], before["bindings"])
    request.node.user_properties.append(
        ("finding", "正規の定義検証と新規下書き。原本のウィザード・固定ファイル容量とは異なる。")
    )
