# 利用者は、商品の仕様を調べるとき、API操作を一覧で確認できる

判定　合格

対象コミット　`ed2219cd4de1a18762055e8a3db74b8061b6ec7d`

[検証した要件と変更履歴](https://github.com/tsuji-tomonori/tsugite-api/blob/ed2219cd4de1a18762055e8a3db74b8061b6ec7d/docs/requirements/items/%E5%88%A9%E7%94%A8%E8%80%85%E3%81%AF%E3%80%81%E5%95%86%E5%93%81%E3%81%AE%E4%BB%95%E6%A7%98%E3%82%92%E8%AA%BF%E3%81%B9%E3%82%8B%E3%81%A8%E3%81%8D%E3%80%81API%E6%93%8D%E4%BD%9C%E3%82%92%E4%B8%80%E8%A6%A7%E3%81%A7%E7%A2%BA%E8%AA%8D%E3%81%A7%E3%81%8D%E3%82%8B.md)

## 実行したテストと証跡

### 商品を公開し、利用者が商品詳細から利用申請できる

`tests/e2e/browser/test_product_publication.py::test_publish_and_apply_from_product_page`

結果　成功（26.205 秒）

選んだ操作の入力と応答仕様

![選んだ操作の入力と応答仕様](../screenshots/publication/operations.png)

### API Docsは各操作の入力・成功応答・エラーとモデルを仕様どおり表示し、承認先で試行できる。

`packages/frontend/tests/test_required_product_views.py::test_docs_match_openapi_operations`

結果　成功（0.014 秒）

実行したコマンド

```sh
/home/runner/work/tsugite-api/tsugite-api/.venv/bin/python -m pytest -q packages/frontend/tests --cov --cov-config=pyproject.toml --junitxml=artifacts/packages-frontend-tests.xml --given-md=artifacts/packages-frontend-tests.md --given-html=artifacts/packages-frontend-tests.html
```

実行結果

```text
packages/frontend/tests/test_required_product_views.py::test_docs_match_openapi_operations　成功
L310 成立　all((term in text for term in ('GET /items', 'GET /items/{sku}', 'sku', '照会する商品コード', '200', '404', '商品が見つかりません', 'StockItem', '在庫数', 'finance', '個人認証情報')))（2回）
L326 成立　control(doc, 'input', 'docs-1-param-0').hasAttribute('required')
L327 成立　'ACCESS_TOKEN' in text
```


[テスト実行記録（JUnit XML）](%E5%88%A9%E7%94%A8%E8%80%85%E3%81%AF%E3%80%81%E5%95%86%E5%93%81%E3%81%AE%E4%BB%95%E6%A7%98%E3%82%92%E8%AA%BF%E3%81%B9%E3%82%8B%E3%81%A8%E3%81%8D%E3%80%81API%E6%93%8D%E4%BD%9C%E3%82%92%E4%B8%80%E8%A6%A7%E3%81%A7%E7%A2%BA%E8%AA%8D%E3%81%A7%E3%81%8D%E3%82%8B.xml)
