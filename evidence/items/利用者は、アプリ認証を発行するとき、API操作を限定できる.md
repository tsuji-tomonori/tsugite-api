# 利用者は、アプリ認証を発行するとき、API操作を限定できる

判定　合格

対象コミット　`c66f33f9ed94a9463169010544b08d5df02a32fb`

[検証した要件と変更履歴](https://github.com/tsuji-tomonori/tsugite-api/blob/c66f33f9ed94a9463169010544b08d5df02a32fb/docs/requirements/items/%E5%88%A9%E7%94%A8%E8%80%85%E3%81%AF%E3%80%81%E3%82%A2%E3%83%97%E3%83%AA%E8%AA%8D%E8%A8%BC%E3%82%92%E7%99%BA%E8%A1%8C%E3%81%99%E3%82%8B%E3%81%A8%E3%81%8D%E3%80%81API%E6%93%8D%E4%BD%9C%E3%82%92%E9%99%90%E5%AE%9A%E3%81%A7%E3%81%8D%E3%82%8B.md)

## 実行したテストと証跡

### 提供者が利用者の操作を選び、送料1,400円のHTTPS応答と権限変更直後の転送停止を照合する

`tests/e2e/browser/test_operation_console.py::test_person_operation_console`

結果　成功（14.389 秒）

利用者とアプリがともに許可された見積計算を短期トークンで実行。HTTPS応答は1,400円

![利用者とアプリがともに許可された見積計算を短期トークンで実行。HTTPS応答は1,400円](../screenshots/operation-permissions/delegate.png)

```text
利用者に参照・計算、アプリに計算・削除を許可し、両方の範囲内である計算だけをAPI Docsに表示。新しいBearerで4個分1,400円を取得。提供者が全操作を外した後は発行済みトークンを403で拒否し、追加のHTTPS転送は0件。
```

### AWS EmulatorのCognito利用者とシステムのトークンを発行し、HTTPS到達・拒否・秘密更新を確認する

`tests/e2e/aws/test_credential_tokens.py::test_client_tokens_reach_https`

結果　成功（8.455 秒）

実行したコマンド

```sh
/home/runner/work/tsugite-api/tsugite-api/.venv/bin/python -m pytest -q tests/e2e/aws --junitxml=artifacts/aws-emulator.xml
```

実行結果

```text
tests/e2e/aws/test_credential_tokens.py::test_client_tokens_reach_https　成功
AWS EmulatorのCognito本人を確認してアプリの短期Bearerを交換。人を持たないシステムの交換・再発行・秘密値更新も確認。TLS接続先の在庫照会は合計4回で、権限外の発注・為替照会、本人の操作権限を停止した後のアプリ呼び出し・旧世代のトークンによる追加転送は0件。
GET /api/me → HTTP 200
PUT /api/workspace/memberships → HTTP 200
POST /api/apis → HTTP 201（2回）
PUT /api/apis/93ddf6c8051446f0bdbe25944eb373dd/publication → HTTP 200
POST /api/apis/93ddf6c8051446f0bdbe25944eb373dd/publication-decisions → HTTP 200
POST /api/apis/93ddf6c8051446f0bdbe25944eb373dd/requests → HTTP 201
POST /api/requests/93ddf6c8051446f0bdbe25944eb373dd/finance/production → HTTP 200
PUT /api/apis/94feaa0ae7784d139627fc0e8a9eaac7/publication → HTTP 200
POST /api/apis/94feaa0ae7784d139627fc0e8a9eaac7/publication-decisions → HTTP 200
POST /api/apis/94feaa0ae7784d139627fc0e8a9eaac7/requests → HTTP 201
POST /api/requests/94feaa0ae7784d139627fc0e8a9eaac7/finance/production → HTTP 200
POST /api/credentials → HTTP 201（2回）
L92 成立　api.post('auth/token', headers=other_identity, json=creds).status_code in {401, 403}（4回）
POST /api/auth/token → HTTP 401（2回）
POST /api/auth/token → HTTP 403
POST /api/auth/token → HTTP 200（4回）
L98 成立　token['token_type'].lower() == 'bearer' and 0 < token['expires_in'] <= 3600（2回）
L99 成立　0 <= token['refresh_after'] <= token['expires_in']（2回）
L100 成立　'no-store' in result.headers['cache-control']（2回）
GET /api/invoke/93ddf6c8051446f0bdbe25944eb373dd/production/finance/items → HTTP 401（4回）
L104 成立　denied.status_code in {401, 403}（2回）
GET /api/invoke/93ddf6c8051446f0bdbe25944eb373dd/production/finance/items → HTTP 200（4回）
L108 成立　success.json() == {'items': [{'sku': 'TS-01', 'stock': 12}]}（2回）
GET /api/access-logs → HTTP 200（2回）
GET /api/audit → HTTP 200（2回）
L120 成立　len(log) == 1 and log[0]['key_id'] == credential['id']（2回）
L122 成立　log[0]['actor'] == subject
L125 成立　{e['action'] for e in events} == {'invoke.start', 'invoke.end'}（2回）
L133 成立　api.post(base + '/orders', headers=auth, json={'units': 3}).status_code == 403（2回）
POST /api/invoke/93ddf6c8051446f0bdbe25944eb373dd/production/finance/orders → HTTP 403（2回）
L134 成立　api.get(rates, headers=auth).status_code == 403（2回）
GET /api/invoke/94feaa0ae7784d139627fc0e8a9eaac7/production/finance/rates/JPY → HTTP 403（2回）
L124 成立　log[0]['actor'] != subject
PUT /api/apis/93ddf6c8051446f0bdbe25944eb373dd/operation-policy → HTTP 200
L142 成立　api.get(base + '/items', headers=issued_tokens['app']).status_code == 403
GET /api/invoke/93ddf6c8051446f0bdbe25944eb373dd/production/finance/items → HTTP 403
L146 成立　token_changed
L148 成立　api.get(base + '/items', headers=new_auth).raise_for_status().json()['items'][0]['stock'] == 12（3回）
POST /api/credentials/bfc910187c3949c58328ab4f96356584/rotate → HTTP 200
L158 成立　secret_changed
L159 成立　api.post('auth/token', json=client).status_code in {401, 403}
L161 成立　api.get(base + '/items', headers=old).status_code in {401, 403}（2回）
L166 成立　api.get(base + '/items', headers={'Authorization': 'Bearer ' + active}).is_success
L167 成立　[(m, p) for m, p in calls if m != 'HEAD'] == [('GET', '/warehouse/v1/items')] * 4
L169 成立　not any((material['client_secret'] in sample for material in (*credentials.values(), replacement_secret)))（4回）
L173 成立　not any((authorization['Authorization'].split(' ', 1)[1] in sample for authorization in issued_tokens.values()))（4回）
```

### 認証情報と利用者の操作制限、世代、発行後の秒境界を照合する。（形式仕様の操作と期待状態を照合する。）

`packages/backend/tests/test_quint_policy.py::test_operation_policy[credentials.lifetimeTest]`

結果　成功（0.001 秒）

実行したコマンド

```sh
/home/runner/work/tsugite-api/tsugite-api/.venv/bin/python -m pytest -q packages/backend/tests --cov --cov-config=pyproject.toml --junitxml=artifacts/packages-backend-tests.xml --given-md=artifacts/packages-backend-tests.md --given-html=artifacts/packages-backend-tests.html
```

実行結果

```text
packages/backend/tests/test_quint_policy.py::test_operation_policy[credentials.lifetimeTest]　成功
L70 成立　code == step['response']（6回）
```

### 認証情報と利用者の操作制限、世代、発行後の秒境界を照合する。（形式仕様の操作と期待状態を照合する。）

`packages/backend/tests/test_quint_policy.py::test_operation_policy[credentials.operationsTest]`

結果　成功（0.001 秒）

実行したコマンド

```sh
/home/runner/work/tsugite-api/tsugite-api/.venv/bin/python -m pytest -q packages/backend/tests --cov --cov-config=pyproject.toml --junitxml=artifacts/packages-backend-tests.xml --given-md=artifacts/packages-backend-tests.md --given-html=artifacts/packages-backend-tests.html
```

実行結果

```text
packages/backend/tests/test_quint_policy.py::test_operation_policy[credentials.operationsTest]　成功
L70 成立　code == step['response']（4回）
```

### 認証情報と利用者の操作制限、世代、発行後の秒境界を照合する。（形式仕様の操作と期待状態を照合する。）

`packages/backend/tests/test_quint_policy.py::test_operation_policy[credentials.rotatedTest]`

結果　成功（0.001 秒）

実行したコマンド

```sh
/home/runner/work/tsugite-api/tsugite-api/.venv/bin/python -m pytest -q packages/backend/tests --cov --cov-config=pyproject.toml --junitxml=artifacts/packages-backend-tests.xml --given-md=artifacts/packages-backend-tests.md --given-html=artifacts/packages-backend-tests.html
```

実行結果

```text
packages/backend/tests/test_quint_policy.py::test_operation_policy[credentials.rotatedTest]　成功
L70 成立　code == step['response']（2回）
```


[テスト実行記録（JUnit XML）](%E5%88%A9%E7%94%A8%E8%80%85%E3%81%AF%E3%80%81%E3%82%A2%E3%83%97%E3%83%AA%E8%AA%8D%E8%A8%BC%E3%82%92%E7%99%BA%E8%A1%8C%E3%81%99%E3%82%8B%E3%81%A8%E3%81%8D%E3%80%81API%E6%93%8D%E4%BD%9C%E3%82%92%E9%99%90%E5%AE%9A%E3%81%A7%E3%81%8D%E3%82%8B.xml)
