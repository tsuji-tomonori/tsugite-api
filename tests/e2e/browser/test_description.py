"""商品説明の入力・保存・Markdown表示を実際の画面で検証する。"""

import os
from pathlib import Path

import pytest
from playwright.sync_api import expect, sync_playwright

from tests.support.catalog_journey import navigate
from tests.support.portal_server import serve_portal
from tests.support.screenshots import capture_image

DESCRIPTION_200 = """## 倉庫別の在庫照会
出荷担当者が、注文を受けた商品をどの倉庫から出荷できるか確認するためのAPIです。

### 確認手順
- 商品コードを指定します。
- **引当可能数**を確認します。

| 項目 | 意味 |
| --- | --- |
| 実在庫 | 倉庫にある数量 |
| 引当可能数 | 新しい注文に使える数量 |

在庫数の単位は個です。倉庫間の移動中は移動先への入庫を待ちます。"""

DESCRIPTION_400 = (
    DESCRIPTION_200
    + """

### 倉庫を比較するとき
同じ商品が複数の倉庫にある場合は、配送先に近い倉庫から順に確認します。数量は倉庫単位で返るため、一つの倉庫からすべて出荷できるか判断できます。

返品検品中の商品は出荷対象から除きます。入庫予定の数量は含みません。結果には最終更新日時が含まれます。出荷前に更新日時を確認してください。欠品時は入荷予定を担当者に確認します。コードの先頭に含まれるゼロも入力してください。"""
)

DESCRIPTION_1000 = (
    DESCRIPTION_400
    + """

### 繁忙期の運用
セール期間中は注文が短時間に集中します。朝の照会結果をそのまま使わず、注文を確定する直前に対象商品の在庫を読み直してください。

1. 注文明細から商品コードと必要数を取り出します。
2. 引当可能数が必要数以上の倉庫を探します。
3. 出荷を依頼したら、注文番号と倉庫コードを記録します。

### 照会結果の読み方
| 結果 | 出荷担当者の対応 |
| --- | --- |
| 在庫あり | 必要数と出荷締切を確認する |
| 在庫なし | 次の入荷予定を確認する |
| 未登録 | 商品コードを商品台帳と照合する |

### 引き継ぎ
担当交代時は、照会した倉庫、商品コード、対象の注文番号を引き継ぎます。個人情報を含む注文メモは記録に転記しません。複数の担当者が同じ注文を扱う場合は、すでに引き当て済みの数量を確認して二重手配を防ぎます。

数量がゼロの倉庫も照会できます。複数の商品は明細ごとに確認します。同じ商品でも色やサイズによって商品コードが異なります。棚卸中の倉庫は出荷日を別途確認してください。分納を希望しない注文は、一度に必要数を用意できる倉庫にまとめます。照会時点の数量は出荷の確約ではありません。予約済みの在庫は新しい注文に割り当てられません。倉庫コードは納品書に記載されたコードと照合できます。不明な場合は物流担当者に連絡してください。"""
)


def test_product_description_round_trip(tmp_path: Path, request: pytest.FixtureRequest) -> None:
    """200・400・1,000文字の本文を保存して再編集し、詳細とプレビューのMarkdown表示を照合する。"""
    env = {**os.environ, "TSUGITE_DEMO": "1", "DATABASE_URL": "sqlite:///" + str(tmp_path / "portal.db")}
    with serve_portal(env) as url, sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=os.getenv("CHROMIUM_PATH") or None)
        page = browser.new_page(viewport={"width": 1000, "height": 850})
        page.goto(url)
        page.get_by_role("button", name="提供チーム", exact=True).click()
        navigate(page, "提供するAPI")
        page.get_by_role("button", name="APIを登録", exact=True).click()
        page.locator("#name").fill("倉庫在庫API")
        page.locator("#api-slug").fill("warehouse-stock")
        page.locator("#connection-summary").click()
        page.locator("#sandbox").select_option("sample-sandbox")
        field = page.get_by_role("textbox", name="用途・説明", exact=True)
        for length, source in ((200, DESCRIPTION_200), (400, DESCRIPTION_400), (1000, DESCRIPTION_1000)):
            assert len(source) == length
            field.fill(source)
            page.get_by_text("説明のプレビュー", exact=True).click()
            preview = page.locator(".description-preview")
            expect(preview.get_by_text(f"{length} / 1,000文字", exact=True)).to_be_visible()
            expect(preview.locator("table").first).to_be_visible()
            preview_text = preview.locator(".product-description").inner_text()
            page.get_by_role(
                "button", name="下書きを保存" if length == 200 else "変更を保存", exact=True
            ).click()
            expect(page.get_by_role("button", name="内容を編集")).to_be_visible()
            page.reload()
            detail = page.locator(".product-description")
            expect(detail.get_by_role("heading", level=2, name="倉庫別の在庫照会")).to_be_visible(
                timeout=30000
            )
            expect(detail.get_by_role("heading", level=3, name="確認手順")).to_be_visible()
            expect(detail.locator("ul > li strong")).to_have_text("引当可能数")
            expect(detail.get_by_role("columnheader", name="項目", exact=True)).to_be_visible()
            expect(detail.get_by_role("cell", name="新しい注文に使える数量")).to_be_visible()
            assert detail.inner_text() == preview_text
            capture_image(
                request.node,
                "publication",
                detail,
                f"description-{length}",
                f"保存した{length}文字の商品説明",
            )
            page.get_by_role("button", name="内容を編集").click()
            expect(field).to_have_value(source)
        field.fill(DESCRIPTION_1000 + "。")
        page.get_by_role("button", name="変更を保存", exact=True).click()
        expect(field).to_have_attribute("aria-invalid", "true")
        expect(field).to_have_value(DESCRIPTION_1000 + "。")
        browser.close()
