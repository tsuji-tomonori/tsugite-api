# 利用者は、APIを探すとき、商品タグで絞り込むことができる

判定　合格

対象コミット　`c66f33f9ed94a9463169010544b08d5df02a32fb`

[検証した要件と変更履歴](https://github.com/tsuji-tomonori/tsugite-api/blob/c66f33f9ed94a9463169010544b08d5df02a32fb/docs/requirements/items/%E5%88%A9%E7%94%A8%E8%80%85%E3%81%AF%E3%80%81API%E3%82%92%E6%8E%A2%E3%81%99%E3%81%A8%E3%81%8D%E3%80%81%E5%95%86%E5%93%81%E3%82%BF%E3%82%B0%E3%81%A7%E7%B5%9E%E3%82%8A%E8%BE%BC%E3%82%80%E3%81%93%E3%81%A8%E3%81%8C%E3%81%A7%E3%81%8D%E3%82%8B.md)

## 実行したテストと証跡

### 登録・編集したタグで検索でき、候補と件数には閲覧できる商品だけが反映される。

`packages/backend/tests/test_catalog_tags.py::test_catalog_tag_selection`

結果　成功（0.392 秒）

実行したコマンド

```sh
/home/runner/work/tsugite-api/tsugite-api/.venv/bin/python -m pytest -q packages/backend/tests --cov --cov-config=pyproject.toml --junitxml=artifacts/packages-backend-tests.xml --given-md=artifacts/packages-backend-tests.md --given-html=artifacts/packages-backend-tests.html
```

実行結果

```text
packages/backend/tests/test_catalog_tags.py::test_catalog_tag_selection　成功
POST /api/demo/provider → HTTP 200
POST /api/demo/consumer → HTTP 200
POST /api/apis → HTTP 201（3回）
L22 成立　item['tags'] == ['物流', '棚卸']
PUT /api/apis/96d7158b80494b4fa9cf97abb544da75/publication → HTTP 200
POST /api/demo/admin → HTTP 200（2回）
POST /api/apis/96d7158b80494b4fa9cf97abb544da75/publication-decisions → HTTP 200
PUT /api/apis/0890bedc71b14ce395da5c8dba07dd0e/publication → HTTP 200
POST /api/apis/0890bedc71b14ce395da5c8dba07dd0e/publication-decisions → HTTP 200
GET /api/catalog-page → HTTP 200（6回）
L28 成立　result['total'] == result['page'] == 1
L29 成立　[row['id'] for row in result['items']] == [item['id']]
L30 成立　set(result['available_tags']) == {'物流', '物流管理', '棚卸'}
L31 成立　page(tag='物流', environment='staging')['total'] == 0
L32 成立　page(tag='未掲載のタグ')['total'] == 0
GET /api/apis → HTTP 200
L34 成立　[row['id'] for row in listed] == [item['id']]
L49 成立　edit()['tags'] == ['物流', '棚卸']
GET /api/apis/96d7158b80494b4fa9cf97abb544da75 → HTTP 200（3回）
PUT /api/apis/96d7158b80494b4fa9cf97abb544da75 → HTTP 200（3回）
L50 成立　edit(tags=['入出庫'])['published']
L51 成立　page(tag='入出庫')['total'] == 1
L52 成立　page(tag='物流')['total'] == 0
L53 成立　edit(tags=[])['tags'] == []
L54 成立　page(tag='入出庫')['total'] == 0
```

### 商品を公開し、利用者が商品詳細から利用申請できる

`tests/e2e/browser/test_product_publication.py::test_publish_and_apply_from_product_page`

結果　成功（25.212 秒）

棚卸タグで絞り込んだAPI一覧

![棚卸タグで絞り込んだAPI一覧](../screenshots/publication/tag-filter.png)

### 従来キーを複数発行し、一つを失効させても同じプロジェクトの別のキーで利用を続けられる。（共有キーでプロジェクトの承認済みAPI全体を選べる）

`packages/backend/tests/test_required_credentials.py::test_legacy_credential_inventory_and_independent_revocation[all-approved]`

結果　成功（0.370 秒）

実行したコマンド

```sh
/home/runner/work/tsugite-api/tsugite-api/.venv/bin/python -m pytest -q packages/backend/tests --cov --cov-config=pyproject.toml --junitxml=artifacts/packages-backend-tests.xml --given-md=artifacts/packages-backend-tests.md --given-html=artifacts/packages-backend-tests.html
```

実行結果

```text
packages/backend/tests/test_required_credentials.py::test_legacy_credential_inventory_and_independent_revocation[all-approved]　成功
POST /api/demo/provider → HTTP 200
POST /api/demo/consumer → HTTP 200
POST /api/apis → HTTP 201
PUT /api/apis/858fa07929fc4f6ba3ede9933a833009/publication → HTTP 200
POST /api/demo/admin → HTTP 200
POST /api/apis/858fa07929fc4f6ba3ede9933a833009/publication-decisions → HTTP 200
POST /api/apis/858fa07929fc4f6ba3ede9933a833009/requests → HTTP 201
POST /api/requests/858fa07929fc4f6ba3ede9933a833009/finance/sandbox → HTTP 200
GET /api/key-assets → HTTP 200
L274 成立　available.status_code == 200 and any((asset['id'] == asset_id for asset in available.json()))
POST /api/keys → HTTP 201（2回）
L279 成立　response.status_code == 201（2回）
L282 成立　first['id'] != second['id'] and first['secret'] != second['secret']
L283 成立　portal.delete(f"/api/keys/{first['id']}", headers=user).json()['revoked']
DELETE /api/keys/f50e3d8f4eef4d6db4a1c5c52ba3e90f → HTTP 200
GET /api/keys → HTTP 200
L285 成立　keys[first['id']]['revoked'] and (not keys[second['id']]['revoked'])
L286 成立　keys[second['id']]['api_ids'] == payload['api_ids']
L290 成立　portal.get(invoke_url, headers=caller).status_code == 200
GET /api/invoke/stock-lookup/sandbox/finance/items → HTTP 200
```

### 従来キーを複数発行し、一つを失効させても同じプロジェクトの別のキーで利用を続けられる。（本人限定キーで指定したAPIを選べる）

`packages/backend/tests/test_required_credentials.py::test_legacy_credential_inventory_and_independent_revocation[specific-api]`

結果　成功（0.365 秒）

実行したコマンド

```sh
/home/runner/work/tsugite-api/tsugite-api/.venv/bin/python -m pytest -q packages/backend/tests --cov --cov-config=pyproject.toml --junitxml=artifacts/packages-backend-tests.xml --given-md=artifacts/packages-backend-tests.md --given-html=artifacts/packages-backend-tests.html
```

実行結果

```text
packages/backend/tests/test_required_credentials.py::test_legacy_credential_inventory_and_independent_revocation[specific-api]　成功
POST /api/demo/provider → HTTP 200
POST /api/demo/consumer → HTTP 200
POST /api/apis → HTTP 201
PUT /api/apis/f116ff8c156b4935a12f3e60572b9903/publication → HTTP 200
POST /api/demo/admin → HTTP 200
POST /api/apis/f116ff8c156b4935a12f3e60572b9903/publication-decisions → HTTP 200
POST /api/apis/f116ff8c156b4935a12f3e60572b9903/requests → HTTP 201
POST /api/requests/f116ff8c156b4935a12f3e60572b9903/finance/sandbox → HTTP 200
GET /api/key-assets → HTTP 200
L274 成立　available.status_code == 200 and any((asset['id'] == asset_id for asset in available.json()))
POST /api/keys → HTTP 201（2回）
L279 成立　response.status_code == 201（2回）
L282 成立　first['id'] != second['id'] and first['secret'] != second['secret']
L283 成立　portal.delete(f"/api/keys/{first['id']}", headers=user).json()['revoked']
DELETE /api/keys/aa7fc5aedf8e4c6aa108c69662e16bf3 → HTTP 200
GET /api/keys → HTTP 200
L285 成立　keys[first['id']]['revoked'] and (not keys[second['id']]['revoked'])
L286 成立　keys[second['id']]['api_ids'] == payload['api_ids']
L290 成立　portal.get(invoke_url, headers=caller).status_code == 200
GET /api/invoke/stock-lookup/sandbox/finance/items → HTTP 200
```

### APIが受け付けた質問をワーカーがDBで検索し、本人の受付番号で公開商品を取得できる。

`packages/backend/tests/test_chat_api.py::test_async_chat_resolves_public_product_through_worker`

結果　成功（0.300 秒）

実行したコマンド

```sh
/home/runner/work/tsugite-api/tsugite-api/.venv/bin/python -m pytest -q packages/backend/tests --cov --cov-config=pyproject.toml --junitxml=artifacts/packages-backend-tests.xml --given-md=artifacts/packages-backend-tests.md --given-html=artifacts/packages-backend-tests.html
```

実行結果

```text
packages/backend/tests/test_chat_api.py::test_async_chat_resolves_public_product_through_worker　成功
POST /api/demo/provider → HTTP 200
POST /api/demo/consumer → HTTP 200
POST /api/apis → HTTP 201
PUT /api/apis/3824a88519b142dfa4b1fd5f36eef1c8/publication → HTTP 200
POST /api/demo/admin → HTTP 200
POST /api/apis/3824a88519b142dfa4b1fd5f36eef1c8/publication-decisions → HTTP 200
POST /api/chat → HTTP 202
GET /api/chat → HTTP 200（2回）
L107 成立　pending['kind'] == 'pending'
L110 成立　(invocation['FunctionName'], invocation['InvocationType']) == ('worker', 'Event')
L114 成立　result['kind'] == 'catalog'
L115 成立　[row['id'] for row in result['products']] == [product]
L116 成立　portal.get('/api/chat', headers=provider, params=params).status_code == 404
GET /api/chat → HTTP 404
```

### 稼働状態とログイン設定を取得し、登録済みの商品を管理者が停止できる。

`packages/backend/tests/test_http_contract.py::test_health_config_and_suspension`

結果　成功（0.294 秒）

実行したコマンド

```sh
/home/runner/work/tsugite-api/tsugite-api/.venv/bin/python -m pytest -q packages/backend/tests --cov --cov-config=pyproject.toml --junitxml=artifacts/packages-backend-tests.xml --given-md=artifacts/packages-backend-tests.md --given-html=artifacts/packages-backend-tests.html
```

実行結果

```text
packages/backend/tests/test_http_contract.py::test_health_config_and_suspension　成功
L66 成立　portal.get('/api/health').json() == {'status': 'ok'}
GET /api/health → HTTP 200
L67 成立　portal.get('/api/config').json()['demo'] is True
GET /api/config → HTTP 200
POST /api/demo/provider → HTTP 200
POST /api/apis → HTTP 201
POST /api/demo/admin → HTTP 200
PUT /api/apis/5e8cc355491541c4897c7cde193758ca/suspension → HTTP 200
L78 成立　result.status_code == 200
L79 成立　result.json()['id'] == asset['id']
```


[テスト実行記録（JUnit XML）](%E5%88%A9%E7%94%A8%E8%80%85%E3%81%AF%E3%80%81API%E3%82%92%E6%8E%A2%E3%81%99%E3%81%A8%E3%81%8D%E3%80%81%E5%95%86%E5%93%81%E3%82%BF%E3%82%B0%E3%81%A7%E7%B5%9E%E3%82%8A%E8%BE%BC%E3%82%80%E3%81%93%E3%81%A8%E3%81%8C%E3%81%A7%E3%81%8D%E3%82%8B.xml)
