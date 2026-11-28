# 提供者は、商品を登録するとき、API識別名を指定できる

判定　合格

対象コミット　`86aa7c5c300b29fc17750d2fe1b6a5484e6a6c82`

[検証した要件と変更履歴](https://github.com/tsuji-tomonori/tsugite-api/blob/86aa7c5c300b29fc17750d2fe1b6a5484e6a6c82/docs/requirements/items/%E6%8F%90%E4%BE%9B%E8%80%85%E3%81%AF%E3%80%81%E5%95%86%E5%93%81%E3%82%92%E7%99%BB%E9%8C%B2%E3%81%99%E3%82%8B%E3%81%A8%E3%81%8D%E3%80%81API%E8%AD%98%E5%88%A5%E5%90%8D%E3%82%92%E6%8C%87%E5%AE%9A%E3%81%A7%E3%81%8D%E3%82%8B.md)

## 実行したテストと証跡

### 重複・改名の拒否と、削除後も元の識別名が予約されていることを確かめる。（形式仕様の操作と期待状態を照合する。）

`packages/backend/tests/test_quint_governance.py::test_reserved_name_history[slug.reservedTest]`

結果　成功（0.197 秒）

実行したコマンド

```sh
/home/runner/work/tsugite-api/tsugite-api/.venv/bin/python -m pytest -q packages/backend/tests --cov --cov-config=pyproject.toml --junitxml=artifacts/packages-backend-tests.xml --given-md=artifacts/packages-backend-tests.md --given-html=artifacts/packages-backend-tests.html
```

実行結果

```text
packages/backend/tests/test_quint_governance.py::test_reserved_name_history[slug.reservedTest]　成功
POST /api/demo/provider → HTTP 200
POST /api/apis → HTTP 422
L254 成立　response.status_code == step['response']（6回）
GET /api/apis → HTTP 200（6回）
L256 成立　any((item['slug'] == FORM['slug'] for item in items)) == (step['lifecycle'] == 'listed')（6回）
POST /api/apis → HTTP 201
POST /api/apis → HTTP 409（2回）
L246 成立　asset is not None（2回）
PUT /api/apis/e7400b46be584b9a985093fde1ebdd3e → HTTP 409
L252 成立　op == 'delete'
DELETE /api/apis/e7400b46be584b9a985093fde1ebdd3e → HTTP 200
```

### API識別名が必須かつ一意で、登録後に変更や再利用ができない。

`packages/backend/tests/test_catalog.py::test_api_slug_is_unique_and_fixed`

結果　成功（0.298 秒）

実行したコマンド

```sh
/home/runner/work/tsugite-api/tsugite-api/.venv/bin/python -m pytest -q packages/backend/tests --cov --cov-config=pyproject.toml --junitxml=artifacts/packages-backend-tests.xml --given-md=artifacts/packages-backend-tests.md --given-html=artifacts/packages-backend-tests.html
```

実行結果

```text
packages/backend/tests/test_catalog.py::test_api_slug_is_unique_and_fixed　成功
POST /api/demo/provider → HTTP 200
L15 成立　portal.post('/api/apis', headers=owner, json=no_slug).status_code == 422
POST /api/apis → HTTP 422（4回）
L17 成立　portal.post('/api/apis', headers=owner, json={**FORM, 'slug': invalid}).status_code == 422（3回）
POST /api/apis → HTTP 201（2回）
L19 成立　original['slug'] == 'stock-lookup'
POST /api/apis → HTTP 409（2回）
L21 成立　conflict.status_code == 409
L22 成立　'このAPI識別名はすでに使われています' in conflict.text
L24 成立　other.raise_for_status().json()['id'] != original['id']
L27 成立　portal.put(url, headers=owner, params=params, json={**FORM, 'slug': 'renamed'}).status_code == 409（6回）
PUT /api/apis/c2f1cb9c22414380a1543edb79f488e8 → HTTP 409
PUT /api/apis/c2f1cb9c22414380a1543edb79f488e8 → HTTP 200
L32 成立　edited['slug'] == original['slug']
DELETE /api/apis/c2f1cb9c22414380a1543edb79f488e8 → HTTP 200
L34 成立　portal.post('/api/apis', headers=owner, json=FORM).status_code == 409
```

### 既存商品に識別名を加えても利用権が残り、識別名と従来のUUIDで同じAPIを呼べる。

`packages/backend/tests/test_catalog.py::test_existing_api_keeps_grants_when_named`

結果　成功（0.551 秒）

実行したコマンド

```sh
/home/runner/work/tsugite-api/tsugite-api/.venv/bin/python -m pytest -q packages/backend/tests --cov --cov-config=pyproject.toml --junitxml=artifacts/packages-backend-tests.xml --given-md=artifacts/packages-backend-tests.md --given-html=artifacts/packages-backend-tests.html
```

実行結果

```text
packages/backend/tests/test_catalog.py::test_existing_api_keeps_grants_when_named　成功
POST /api/demo/provider → HTTP 200
POST /api/demo/consumer → HTTP 200
POST /api/apis → HTTP 201
PUT /api/apis/84cf9d1f9679412ca9eb1de9f9d556a6/publication → HTTP 200
POST /api/demo/admin → HTTP 200
POST /api/apis/84cf9d1f9679412ca9eb1de9f9d556a6/publication-decisions → HTTP 200
POST /api/apis/84cf9d1f9679412ca9eb1de9f9d556a6/requests → HTTP 201
POST /api/requests/84cf9d1f9679412ca9eb1de9f9d556a6/finance/sandbox → HTTP 200
POST /api/credentials → HTTP 201
GET /api/apis/84cf9d1f9679412ca9eb1de9f9d556a6 → HTTP 200
L52 成立　item['slug'] is None
L53 成立　portal.get(legacy_path, headers=call).status_code == 200
GET /api/invoke/84cf9d1f9679412ca9eb1de9f9d556a6/sandbox/finance/items → HTTP 200（2回）
L54 成立　portal.get(path, headers=call).status_code == 404
GET /api/invoke/stock-lookup/sandbox/finance/items → HTTP 404
PUT /api/apis/84cf9d1f9679412ca9eb1de9f9d556a6 → HTTP 200
L61 成立　updated['published'] and updated['slug'] == FORM['slug']
GET /api/invoke/stock-lookup/sandbox/finance/items → HTTP 200
L64 成立　named_call.json() == portal.get(legacy_path, headers=call).raise_for_status().json()
GET /api/access-logs → HTTP 200
L70 成立　any((row['request_id'] == named_call.headers['x-request-id'] for row in audited))
```

### デモの提供者と利用者が公開・申請・承認・実行・権限取消を画面で完了できる

`tests/e2e/browser/test_portal.py::test_user_flow`

結果　成功（17.867 秒）

SKUを指定し、API Docs内で短期認証を発行して得たHTTPステータスと応答本文

![SKUを指定し、API Docs内で短期認証を発行して得たHTTPステータスと応答本文](../screenshots/demo/06-invoked.png)


[テスト実行記録（JUnit XML）](%E6%8F%90%E4%BE%9B%E8%80%85%E3%81%AF%E3%80%81%E5%95%86%E5%93%81%E3%82%92%E7%99%BB%E9%8C%B2%E3%81%99%E3%82%8B%E3%81%A8%E3%81%8D%E3%80%81API%E8%AD%98%E5%88%A5%E5%90%8D%E3%82%92%E6%8C%87%E5%AE%9A%E3%81%A7%E3%81%8D%E3%82%8B.xml)
