# 利用者は、プロジェクトで認証情報を使い分けるとき、APIキーを発行できる

判定　合格

対象コミット　`86aa7c5c300b29fc17750d2fe1b6a5484e6a6c82`

[検証した要件と変更履歴](https://github.com/tsuji-tomonori/tsugite-api/blob/86aa7c5c300b29fc17750d2fe1b6a5484e6a6c82/docs/requirements/items/%E5%88%A9%E7%94%A8%E8%80%85%E3%81%AF%E3%80%81%E3%83%97%E3%83%AD%E3%82%B8%E3%82%A7%E3%82%AF%E3%83%88%E3%81%A7%E8%AA%8D%E8%A8%BC%E6%83%85%E5%A0%B1%E3%82%92%E4%BD%BF%E3%81%84%E5%88%86%E3%81%91%E3%82%8B%E3%81%A8%E3%81%8D%E3%80%81API%E3%82%AD%E3%83%BC%E3%82%92%E7%99%BA%E8%A1%8C%E3%81%A7%E3%81%8D%E3%82%8B.md)

## 実行したテストと証跡

### 管理者が組織階層と兼務を設定し、リーダーがキー・利用状況・停止と再開を操作する

`tests/e2e/browser/test_workspace_console.py::test_workspace_key_console`

結果　成功（14.784 秒）

同じプロジェクトの本人専用キーと共有キー。範囲と状態を確認

![同じプロジェクトの本人専用キーと共有キー。範囲と状態を確認](../screenshots/workspace/keys.png)

### EmulatorのCognitoと共有・本人キーでHTTPS接続先を呼び、別人・範囲外・失効を拒否する

`tests/e2e/aws/test_scoped_keys.py::test_scoped_keys_reach_https`

結果　成功（2.250 秒）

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
PUT /api/apis/f9002cf0008947c990038a6a832eeb70/publication → HTTP 200
POST /api/apis/f9002cf0008947c990038a6a832eeb70/publication-decisions → HTTP 200
POST /api/apis/f9002cf0008947c990038a6a832eeb70/requests → HTTP 201
POST /api/requests/f9002cf0008947c990038a6a832eeb70/finance/production → HTTP 200
PUT /api/apis/57f312f9148f4252a1423bd86fde8710/publication → HTTP 200
POST /api/apis/57f312f9148f4252a1423bd86fde8710/publication-decisions → HTTP 200
POST /api/apis/57f312f9148f4252a1423bd86fde8710/requests → HTTP 201
POST /api/requests/57f312f9148f4252a1423bd86fde8710/finance/production → HTTP 200
POST /api/keys → HTTP 201（2回）
GET /api/invoke/f9002cf0008947c990038a6a832eeb70/production/finance/items → HTTP 200（2回）
L103 成立　success.raise_for_status().json() == {'items': [{'sku': 'TS-01', 'stock': 12}]}（2回）
GET /api/audit → HTTP 200（2回）
L108 成立　{e['action'] for e in journal} == {'invoke.start', 'invoke.end'}（2回）
GET /api/access-logs → HTTP 200（2回）
L114 成立　len(logs) == 1（2回）
L116 成立　(log['key_id'], log['request_id'], log['method'], log['operation'], log['status']) == (issued[kind]['id'], trace, 'GET', '/items', 200)（6回）
L126 成立　all((key['secret'] not in sample for key in issued.values()))（2回）
L128 成立　api.get(read_rates, headers=auth).status_code == 403（2回）
GET /api/invoke/57f312f9148f4252a1423bd86fde8710/production/finance/rates/JPY → HTTP 403（2回）
GET /api/invoke/f9002cf0008947c990038a6a832eeb70/production/finance/items → HTTP 403
L131 成立　stolen.status_code in {401, 403}
DELETE /api/keys/14c44e6316864a388e17524c9a571f68 → HTTP 200
L134 成立　api.get(read_stock, headers=auth).status_code in {401, 403}（2回）
GET /api/invoke/f9002cf0008947c990038a6a832eeb70/production/finance/items → HTTP 401（2回）
DELETE /api/keys/768ff742d4a44358b9a3b39415b886d8 → HTTP 200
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

結果　成功（0.354 秒）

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
PUT /api/apis/21c2e7131a5440729988222877538605/publication → HTTP 200
POST /api/demo/admin → HTTP 200
POST /api/apis/21c2e7131a5440729988222877538605/publication-decisions → HTTP 200
POST /api/apis/21c2e7131a5440729988222877538605/requests → HTTP 201
POST /api/requests/21c2e7131a5440729988222877538605/finance/sandbox → HTTP 200
GET /api/key-assets → HTTP 200
L274 成立　available.status_code == 200 and any((asset['id'] == asset_id for asset in available.json()))
POST /api/keys → HTTP 201（2回）
L279 成立　response.status_code == 201（2回）
L282 成立　first['id'] != second['id'] and first['secret'] != second['secret']
L283 成立　portal.delete(f"/api/keys/{first['id']}", headers=user).json()['revoked']
DELETE /api/keys/133ed9bd59564e8c9cc23a32eb3a6530 → HTTP 200
GET /api/keys → HTTP 200
L285 成立　keys[first['id']]['revoked'] and (not keys[second['id']]['revoked'])
L286 成立　keys[second['id']]['api_ids'] == payload['api_ids']
L290 成立　portal.get(invoke_url, headers=caller).status_code == 200
GET /api/invoke/stock-lookup/sandbox/finance/items → HTTP 200
```

### 従来キーを複数発行し、一つを失効させても同じプロジェクトの別のキーで利用を続けられる。（本人限定キーで指定したAPIを選べる）

`packages/backend/tests/test_required_credentials.py::test_legacy_credential_inventory_and_independent_revocation[specific-api]`

結果　成功（0.248 秒）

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
PUT /api/apis/57ba651175784ffcab89f73613de7ebf/publication → HTTP 200
POST /api/demo/admin → HTTP 200
POST /api/apis/57ba651175784ffcab89f73613de7ebf/publication-decisions → HTTP 200
POST /api/apis/57ba651175784ffcab89f73613de7ebf/requests → HTTP 201
POST /api/requests/57ba651175784ffcab89f73613de7ebf/finance/sandbox → HTTP 200
GET /api/key-assets → HTTP 200
L274 成立　available.status_code == 200 and any((asset['id'] == asset_id for asset in available.json()))
POST /api/keys → HTTP 201（2回）
L279 成立　response.status_code == 201（2回）
L282 成立　first['id'] != second['id'] and first['secret'] != second['secret']
L283 成立　portal.delete(f"/api/keys/{first['id']}", headers=user).json()['revoked']
DELETE /api/keys/53b06114556a4b3f8623b89564c0b732 → HTTP 200
GET /api/keys → HTTP 200
L285 成立　keys[first['id']]['revoked'] and (not keys[second['id']]['revoked'])
L286 成立　keys[second['id']]['api_ids'] == payload['api_ids']
L290 成立　portal.get(invoke_url, headers=caller).status_code == 200
GET /api/invoke/stock-lookup/sandbox/finance/items → HTTP 200
```


[テスト実行記録（JUnit XML）](%E5%88%A9%E7%94%A8%E8%80%85%E3%81%AF%E3%80%81%E3%83%97%E3%83%AD%E3%82%B8%E3%82%A7%E3%82%AF%E3%83%88%E3%81%A7%E8%AA%8D%E8%A8%BC%E6%83%85%E5%A0%B1%E3%82%92%E4%BD%BF%E3%81%84%E5%88%86%E3%81%91%E3%82%8B%E3%81%A8%E3%81%8D%E3%80%81API%E3%82%AD%E3%83%BC%E3%82%92%E7%99%BA%E8%A1%8C%E3%81%A7%E3%81%8D%E3%82%8B.xml)
