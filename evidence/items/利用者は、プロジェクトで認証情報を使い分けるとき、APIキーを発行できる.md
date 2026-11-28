# 利用者は、プロジェクトで認証情報を使い分けるとき、APIキーを発行できる

判定　合格

対象コミット　`c66f33f9ed94a9463169010544b08d5df02a32fb`

[検証した要件と変更履歴](https://github.com/tsuji-tomonori/tsugite-api/blob/c66f33f9ed94a9463169010544b08d5df02a32fb/docs/requirements/items/%E5%88%A9%E7%94%A8%E8%80%85%E3%81%AF%E3%80%81%E3%83%97%E3%83%AD%E3%82%B8%E3%82%A7%E3%82%AF%E3%83%88%E3%81%A7%E8%AA%8D%E8%A8%BC%E6%83%85%E5%A0%B1%E3%82%92%E4%BD%BF%E3%81%84%E5%88%86%E3%81%91%E3%82%8B%E3%81%A8%E3%81%8D%E3%80%81API%E3%82%AD%E3%83%BC%E3%82%92%E7%99%BA%E8%A1%8C%E3%81%A7%E3%81%8D%E3%82%8B.md)

## 実行したテストと証跡

### 管理者が組織階層と兼務を設定し、リーダーがキー・利用状況・停止と再開を操作する

`tests/e2e/browser/test_workspace_console.py::test_workspace_key_console`

結果　成功（16.076 秒）

同じプロジェクトの本人専用キーと共有キー。範囲と状態を確認

![同じプロジェクトの本人専用キーと共有キー。範囲と状態を確認](../screenshots/workspace/keys.png)

### EmulatorのCognitoと共有・本人キーでHTTPS接続先を呼び、別人・範囲外・失効を拒否する

`tests/e2e/aws/test_scoped_keys.py::test_scoped_keys_reach_https`

結果　成功（2.813 秒）

実行したコマンド

```sh
/home/runner/work/tsugite-api/tsugite-api/.venv/bin/python -m pytest -q tests/e2e/aws --junitxml=artifacts/aws-emulator.xml
```

実行結果

```text
tests/e2e/aws/test_scoped_keys.py::test_scoped_keys_reach_https　成功
EmulatorのCognitoで同一プロジェクトの2人を認証。共有キーと本人キーは在庫照会を各1回実行し、TLS接続先がSKU TS-01・在庫12を返した。スコープ外の為替照会2回、別人による本人キーの使用（HTTP 403）、失効後2回の業務転送は0件。成功2件のキーIDをアクセスログで照合。
GET /api/me → HTTP 200（2回）
L73 成立　peer_identity['projects'] == ['finance'] and peer_identity['subject'] != subject
POST /api/apis → HTTP 201（2回）
PUT /api/apis/eeaab4b12604450696b585d73f921b37/publication → HTTP 200
POST /api/apis/eeaab4b12604450696b585d73f921b37/publication-decisions → HTTP 200
POST /api/apis/eeaab4b12604450696b585d73f921b37/requests → HTTP 201
POST /api/requests/eeaab4b12604450696b585d73f921b37/finance/production → HTTP 200
PUT /api/apis/1f5ca9d57f3f43069a223a654a42d426/publication → HTTP 200
POST /api/apis/1f5ca9d57f3f43069a223a654a42d426/publication-decisions → HTTP 200
POST /api/apis/1f5ca9d57f3f43069a223a654a42d426/requests → HTTP 201
POST /api/requests/1f5ca9d57f3f43069a223a654a42d426/finance/production → HTTP 200
POST /api/keys → HTTP 201（2回）
GET /api/invoke/eeaab4b12604450696b585d73f921b37/production/finance/items → HTTP 200（2回）
L103 成立　success.raise_for_status().json() == {'items': [{'sku': 'TS-01', 'stock': 12}]}（2回）
GET /api/audit → HTTP 200（2回）
L108 成立　{e['action'] for e in journal} == {'invoke.start', 'invoke.end'}（2回）
GET /api/access-logs → HTTP 200（2回）
L114 成立　len(logs) == 1（2回）
L116 成立　(log['key_id'], log['request_id'], log['method'], log['operation'], log['status']) == (issued[kind]['id'], trace, 'GET', '/items', 200)（6回）
L126 成立　all((key['secret'] not in sample for key in issued.values()))（2回）
L128 成立　api.get(read_rates, headers=auth).status_code == 403（2回）
GET /api/invoke/1f5ca9d57f3f43069a223a654a42d426/production/finance/rates/JPY → HTTP 403（2回）
GET /api/invoke/eeaab4b12604450696b585d73f921b37/production/finance/items → HTTP 403
L131 成立　stolen.status_code in {401, 403}
DELETE /api/keys/bb45e1093f00428d84861fede3905a3b → HTTP 200
L134 成立　api.get(read_stock, headers=auth).status_code in {401, 403}（2回）
GET /api/invoke/eeaab4b12604450696b585d73f921b37/production/finance/items → HTTP 401（2回）
DELETE /api/keys/f21ccc4600524f2685fe64755bad8909 → HTTP 200
L136 成立　upstream == [('GET', '/warehouse/v1/items')] * 2
```

### 本人、別人、共有キーとマシンの権利を区別し、停止・失効を即時反映する。（形式仕様の操作と期待状態を照合する。）

`packages/backend/tests/test_quint_policy.py::test_entitlement_policy[entitlement.principalTest]`

結果　成功（0.001 秒）

実行したコマンド

```sh
/home/runner/work/tsugite-api/tsugite-api/.venv/bin/python -m pytest -q packages/backend/tests --cov --cov-config=pyproject.toml --junitxml=artifacts/packages-backend-tests.xml --given-md=artifacts/packages-backend-tests.md --given-html=artifacts/packages-backend-tests.html
```

実行結果

```text
packages/backend/tests/test_quint_policy.py::test_entitlement_policy[entitlement.principalTest]　成功
L104 成立　error.status_code == 403（4回）
L106 成立　allowed == step['permitted']（7回）
```

### 本人、別人、共有キーとマシンの権利を区別し、停止・失効を即時反映する。（形式仕様の操作と期待状態を照合する。）

`packages/backend/tests/test_quint_policy.py::test_entitlement_policy[entitlement.stopTest]`

結果　成功（0.001 秒）

実行したコマンド

```sh
/home/runner/work/tsugite-api/tsugite-api/.venv/bin/python -m pytest -q packages/backend/tests --cov --cov-config=pyproject.toml --junitxml=artifacts/packages-backend-tests.xml --given-md=artifacts/packages-backend-tests.md --given-html=artifacts/packages-backend-tests.html
```

実行結果

```text
packages/backend/tests/test_quint_policy.py::test_entitlement_policy[entitlement.stopTest]　成功
L104 成立　error.status_code == 403（5回）
L106 成立　allowed == step['permitted']（7回）
```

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


[テスト実行記録（JUnit XML）](%E5%88%A9%E7%94%A8%E8%80%85%E3%81%AF%E3%80%81%E3%83%97%E3%83%AD%E3%82%B8%E3%82%A7%E3%82%AF%E3%83%88%E3%81%A7%E8%AA%8D%E8%A8%BC%E6%83%85%E5%A0%B1%E3%82%92%E4%BD%BF%E3%81%84%E5%88%86%E3%81%91%E3%82%8B%E3%81%A8%E3%81%8D%E3%80%81API%E3%82%AD%E3%83%BC%E3%82%92%E7%99%BA%E8%A1%8C%E3%81%A7%E3%81%8D%E3%82%8B.xml)
