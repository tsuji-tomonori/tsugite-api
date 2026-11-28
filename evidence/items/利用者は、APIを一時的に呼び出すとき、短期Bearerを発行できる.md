# 利用者は、APIを一時的に呼び出すとき、短期Bearerを発行できる

判定　合格

対象コミット　`fbd3c6ebe3106d83605b6a738f0b0fcd8d5201a8`

[検証した要件と変更履歴](https://github.com/tsuji-tomonori/tsugite-api/blob/fbd3c6ebe3106d83605b6a738f0b0fcd8d5201a8/docs/requirements/items/%E5%88%A9%E7%94%A8%E8%80%85%E3%81%AF%E3%80%81API%E3%82%92%E4%B8%80%E6%99%82%E7%9A%84%E3%81%AB%E5%91%BC%E3%81%B3%E5%87%BA%E3%81%99%E3%81%A8%E3%81%8D%E3%80%81%E7%9F%AD%E6%9C%9FBearer%E3%82%92%E7%99%BA%E8%A1%8C%E3%81%A7%E3%81%8D%E3%82%8B.md)

## 実行したテストと証跡

### ブラウザーで3方式を発行し、実時計で1分後に更新、シークレット変更・失効まで確認する

`tests/e2e/browser/test_credentials_console.py::test_credentials_console`

結果　成功（66.174 秒）

短期Bearer・アプリ・システム認証の一覧と対象操作、更新条件

![短期Bearer・アプリ・システム認証の一覧と対象操作、更新条件](../screenshots/credentials/credentials.png)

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

### 認証方式に応じた手順で期限付きトークンを発行し、利用後は対象の認証情報だけを失効させる。（本人の短期Bearerで承認済みAPI全体を呼べる）

`packages/backend/tests/test_required_credentials.py::test_issue_use_and_retire_credentials[bearer-all]`

結果　成功（0.217 秒）

実行したコマンド

```sh
/home/runner/work/tsugite-api/tsugite-api/.venv/bin/python -m pytest -q packages/backend/tests --cov --cov-config=pyproject.toml --junitxml=artifacts/packages-backend-tests.xml --given-md=artifacts/packages-backend-tests.md --given-html=artifacts/packages-backend-tests.html
```

実行結果

```text
packages/backend/tests/test_required_credentials.py::test_issue_use_and_retire_credentials[bearer-all]　成功
POST /api/demo/provider → HTTP 200
POST /api/demo/consumer → HTTP 200
POST /api/demo/admin → HTTP 200（2回）
POST /api/apis → HTTP 201
PUT /api/apis/3c3bef9b5a734211943eb9099a4c3b59/publication → HTTP 200
POST /api/apis/3c3bef9b5a734211943eb9099a4c3b59/publication-decisions → HTTP 200
POST /api/apis/3c3bef9b5a734211943eb9099a4c3b59/requests → HTTP 201
POST /api/requests/3c3bef9b5a734211943eb9099a4c3b59/finance/sandbox → HTTP 200
GET /api/me → HTTP 200
PUT /api/workspace/memberships → HTTP 200
L62 成立　assigned.status_code == 200
POST /api/credentials → HTTP 201
L81 成立　issued.status_code == 201
L84 成立　item['project'] == 'finance' and item['kind'] == kind and (item['mode'] == mode)
L93 成立　token['token_type'] == 'Bearer' and 0 < token['expires_in'] <= 720
L94 成立　0 < token['refresh_after'] <= 240 and token['refresh_at'] < token['expires_at']
L95 成立　portal.get(invoke_url, headers={'Authorization': f"Bearer {token['access_token']}"}).status_code == 200（6回）
GET /api/invoke/stock-lookup/sandbox/finance/items → HTTP 200
DELETE /api/keys/8d508e7b20f34481b7061dcdfda55708 → HTTP 200
L106 成立　retired.status_code == 200 and retired.json()['revoked']
GET /api/keys → HTTP 200
L108 成立　any((key['id'] == key_id and key['revoked'] for key in keys))
```

### 認証方式に応じた手順で期限付きトークンを発行し、利用後は対象の認証情報だけを失効させる。（共有の短期Bearerを指定のAPIで利用できる）

`packages/backend/tests/test_required_credentials.py::test_issue_use_and_retire_credentials[bearer-project]`

結果　成功（0.212 秒）

実行したコマンド

```sh
/home/runner/work/tsugite-api/tsugite-api/.venv/bin/python -m pytest -q packages/backend/tests --cov --cov-config=pyproject.toml --junitxml=artifacts/packages-backend-tests.xml --given-md=artifacts/packages-backend-tests.md --given-html=artifacts/packages-backend-tests.html
```

実行結果

```text
packages/backend/tests/test_required_credentials.py::test_issue_use_and_retire_credentials[bearer-project]　成功
POST /api/demo/provider → HTTP 200
POST /api/demo/consumer → HTTP 200
POST /api/demo/admin → HTTP 200（2回）
POST /api/apis → HTTP 201
PUT /api/apis/33bfbbf456e749e6b316a9f99beb5cfc/publication → HTTP 200
POST /api/apis/33bfbbf456e749e6b316a9f99beb5cfc/publication-decisions → HTTP 200
POST /api/apis/33bfbbf456e749e6b316a9f99beb5cfc/requests → HTTP 201
POST /api/requests/33bfbbf456e749e6b316a9f99beb5cfc/finance/sandbox → HTTP 200
GET /api/me → HTTP 200
PUT /api/workspace/memberships → HTTP 200
L62 成立　assigned.status_code == 200
POST /api/credentials → HTTP 201
L81 成立　issued.status_code == 201
L84 成立　item['project'] == 'finance' and item['kind'] == kind and (item['mode'] == mode)
L93 成立　token['token_type'] == 'Bearer' and 0 < token['expires_in'] <= 720
L94 成立　0 < token['refresh_after'] <= 240 and token['refresh_at'] < token['expires_at']
L95 成立　portal.get(invoke_url, headers={'Authorization': f"Bearer {token['access_token']}"}).status_code == 200（6回）
GET /api/invoke/stock-lookup/sandbox/finance/items → HTTP 200
DELETE /api/keys/55c9188ed3e94f80b7154e380667f0ca → HTTP 200
L106 成立　retired.status_code == 200 and retired.json()['revoked']
GET /api/keys → HTTP 200
L108 成立　any((key['id'] == key_id and key['revoked'] for key in keys))
```

### 認証方式に応じた手順で期限付きトークンを発行し、利用後は対象の認証情報だけを失効させる。（アプリと本人の資格で指定のAPIを利用できる）

`packages/backend/tests/test_required_credentials.py::test_issue_use_and_retire_credentials[app-personal]`

結果　成功（0.256 秒）

実行したコマンド

```sh
/home/runner/work/tsugite-api/tsugite-api/.venv/bin/python -m pytest -q packages/backend/tests --cov --cov-config=pyproject.toml --junitxml=artifacts/packages-backend-tests.xml --given-md=artifacts/packages-backend-tests.md --given-html=artifacts/packages-backend-tests.html
```

実行結果

```text
packages/backend/tests/test_required_credentials.py::test_issue_use_and_retire_credentials[app-personal]　成功
POST /api/demo/provider → HTTP 200
POST /api/demo/consumer → HTTP 200
POST /api/demo/admin → HTTP 200（2回）
POST /api/apis → HTTP 201
PUT /api/apis/239c6984988b46c198aba11770872c06/publication → HTTP 200
POST /api/apis/239c6984988b46c198aba11770872c06/publication-decisions → HTTP 200
POST /api/apis/239c6984988b46c198aba11770872c06/requests → HTTP 201
POST /api/requests/239c6984988b46c198aba11770872c06/finance/sandbox → HTTP 200
GET /api/me → HTTP 200
PUT /api/workspace/memberships → HTTP 200
L62 成立　assigned.status_code == 200
GET /api/credentials/options → HTTP 200
POST /api/credentials → HTTP 201
L81 成立　issued.status_code == 201
L84 成立　item['project'] == 'finance' and item['kind'] == kind and (item['mode'] == mode)
POST /api/auth/token → HTTP 200（2回）
L91 成立　token_result.status_code == 200
L93 成立　token['token_type'] == 'Bearer' and 0 < token['expires_in'] <= 720
L94 成立　0 < token['refresh_after'] <= 240 and token['refresh_at'] < token['expires_at']
L95 成立　portal.get(invoke_url, headers={'Authorization': f"Bearer {token['access_token']}"}).status_code == 200（6回）
GET /api/invoke/stock-lookup/sandbox/finance/items → HTTP 200
POST /api/credentials/9e46098cc0cf4234acd6f8f9f7770acc/rotate → HTTP 200
L101 成立　rotated.status_code == 200
L102 成立　rotated.json()['client_secret'] != item['client_secret']
L104 成立　updated_token.status_code == 200 and updated_token.json()['access_token']
DELETE /api/keys/9e46098cc0cf4234acd6f8f9f7770acc → HTTP 200
L106 成立　retired.status_code == 200 and retired.json()['revoked']
GET /api/keys → HTTP 200
L108 成立　any((key['id'] == key_id and key['revoked'] for key in keys))
```

### 認証方式に応じた手順で期限付きトークンを発行し、利用後は対象の認証情報だけを失効させる。（共有アプリで指定したメンバーが承認済み操作を利用できる）

`packages/backend/tests/test_required_credentials.py::test_issue_use_and_retire_credentials[app-for-members]`

結果　成功（0.352 秒）

実行したコマンド

```sh
/home/runner/work/tsugite-api/tsugite-api/.venv/bin/python -m pytest -q packages/backend/tests --cov --cov-config=pyproject.toml --junitxml=artifacts/packages-backend-tests.xml --given-md=artifacts/packages-backend-tests.md --given-html=artifacts/packages-backend-tests.html
```

実行結果

```text
packages/backend/tests/test_required_credentials.py::test_issue_use_and_retire_credentials[app-for-members]　成功
POST /api/demo/provider → HTTP 200
POST /api/demo/consumer → HTTP 200
POST /api/demo/admin → HTTP 200（2回）
POST /api/apis → HTTP 201
PUT /api/apis/281c035ccd294827b678fb3b40464297/publication → HTTP 200
POST /api/apis/281c035ccd294827b678fb3b40464297/publication-decisions → HTTP 200
POST /api/apis/281c035ccd294827b678fb3b40464297/requests → HTTP 201
POST /api/requests/281c035ccd294827b678fb3b40464297/finance/sandbox → HTTP 200
GET /api/me → HTTP 200
PUT /api/workspace/memberships → HTTP 200
L62 成立　assigned.status_code == 200
GET /api/credentials/options → HTTP 200
POST /api/credentials → HTTP 201
L81 成立　issued.status_code == 201
L84 成立　item['project'] == 'finance' and item['kind'] == kind and (item['mode'] == mode)
POST /api/auth/token → HTTP 200（2回）
L91 成立　token_result.status_code == 200
L93 成立　token['token_type'] == 'Bearer' and 0 < token['expires_in'] <= 720
L94 成立　0 < token['refresh_after'] <= 240 and token['refresh_at'] < token['expires_at']
L95 成立　portal.get(invoke_url, headers={'Authorization': f"Bearer {token['access_token']}"}).status_code == 200（6回）
GET /api/invoke/stock-lookup/sandbox/finance/items → HTTP 200
POST /api/credentials/5aa20bbc381949cd8d8292dd4b6a9f87/rotate → HTTP 200
L101 成立　rotated.status_code == 200
L102 成立　rotated.json()['client_secret'] != item['client_secret']
L104 成立　updated_token.status_code == 200 and updated_token.json()['access_token']
DELETE /api/keys/5aa20bbc381949cd8d8292dd4b6a9f87 → HTTP 200
L106 成立　retired.status_code == 200 and retired.json()['revoked']
GET /api/keys → HTTP 200
L108 成立　any((key['id'] == key_id and key['revoked'] for key in keys))
```

### 認証方式に応じた手順で期限付きトークンを発行し、利用後は対象の認証情報だけを失効させる。（プロジェクトのリーダーがシステム認証を発行し、利用者のログインなしで交換できる）

`packages/backend/tests/test_required_credentials.py::test_issue_use_and_retire_credentials[system-project]`

結果　成功（0.624 秒）

実行したコマンド

```sh
/home/runner/work/tsugite-api/tsugite-api/.venv/bin/python -m pytest -q packages/backend/tests --cov --cov-config=pyproject.toml --junitxml=artifacts/packages-backend-tests.xml --given-md=artifacts/packages-backend-tests.md --given-html=artifacts/packages-backend-tests.html
```

実行結果

```text
packages/backend/tests/test_required_credentials.py::test_issue_use_and_retire_credentials[system-project]　成功
POST /api/demo/provider → HTTP 200
POST /api/demo/consumer → HTTP 200
POST /api/demo/admin → HTTP 200（2回）
POST /api/apis → HTTP 201
PUT /api/apis/d6a5616302dc4177a0ca38f2c84a2e1e/publication → HTTP 200
POST /api/apis/d6a5616302dc4177a0ca38f2c84a2e1e/publication-decisions → HTTP 200
POST /api/apis/d6a5616302dc4177a0ca38f2c84a2e1e/requests → HTTP 201
POST /api/requests/d6a5616302dc4177a0ca38f2c84a2e1e/finance/sandbox → HTTP 200
GET /api/me → HTTP 200
PUT /api/workspace/memberships → HTTP 200
L62 成立　assigned.status_code == 200
POST /api/credentials → HTTP 201
L81 成立　issued.status_code == 201
L84 成立　item['project'] == 'finance' and item['kind'] == kind and (item['mode'] == mode)
POST /api/auth/token → HTTP 200（2回）
L91 成立　token_result.status_code == 200
L93 成立　token['token_type'] == 'Bearer' and 0 < token['expires_in'] <= 720
L94 成立　0 < token['refresh_after'] <= 240 and token['refresh_at'] < token['expires_at']
L95 成立　portal.get(invoke_url, headers={'Authorization': f"Bearer {token['access_token']}"}).status_code == 200（6回）
GET /api/invoke/stock-lookup/sandbox/finance/items → HTTP 200
POST /api/credentials/06c1dd4fbb634fcd9abea49bd63987e0/rotate → HTTP 200
L101 成立　rotated.status_code == 200
L102 成立　rotated.json()['client_secret'] != item['client_secret']
L104 成立　updated_token.status_code == 200 and updated_token.json()['access_token']
DELETE /api/keys/06c1dd4fbb634fcd9abea49bd63987e0 → HTTP 200
L106 成立　retired.status_code == 200 and retired.json()['revoked']
GET /api/keys → HTTP 200
L108 成立　any((key['id'] == key_id and key['revoked'] for key in keys))
```


[テスト実行記録（JUnit XML）](%E5%88%A9%E7%94%A8%E8%80%85%E3%81%AF%E3%80%81API%E3%82%92%E4%B8%80%E6%99%82%E7%9A%84%E3%81%AB%E5%91%BC%E3%81%B3%E5%87%BA%E3%81%99%E3%81%A8%E3%81%8D%E3%80%81%E7%9F%AD%E6%9C%9FBearer%E3%82%92%E7%99%BA%E8%A1%8C%E3%81%A7%E3%81%8D%E3%82%8B.xml)
