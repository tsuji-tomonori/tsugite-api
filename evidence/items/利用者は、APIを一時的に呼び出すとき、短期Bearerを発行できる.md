# 利用者は、APIを一時的に呼び出すとき、短期Bearerを発行できる

判定　合格

対象コミット　`86aa7c5c300b29fc17750d2fe1b6a5484e6a6c82`

[検証した要件と変更履歴](https://github.com/tsuji-tomonori/tsugite-api/blob/86aa7c5c300b29fc17750d2fe1b6a5484e6a6c82/docs/requirements/items/%E5%88%A9%E7%94%A8%E8%80%85%E3%81%AF%E3%80%81API%E3%82%92%E4%B8%80%E6%99%82%E7%9A%84%E3%81%AB%E5%91%BC%E3%81%B3%E5%87%BA%E3%81%99%E3%81%A8%E3%81%8D%E3%80%81%E7%9F%AD%E6%9C%9FBearer%E3%82%92%E7%99%BA%E8%A1%8C%E3%81%A7%E3%81%8D%E3%82%8B.md)

## 実行したテストと証跡

### ブラウザーで3方式を発行し、実時計で1分後に更新、シークレット変更・失効まで確認する

`tests/e2e/browser/test_credentials_console.py::test_credentials_console`

結果　成功（67.480 秒）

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

結果　成功（0.000 秒）

実行したコマンド

```sh
/home/runner/work/tsugite-api/tsugite-api/.venv/bin/python -m pytest -q packages/backend/tests --cov --cov-config=pyproject.toml --junitxml=artifacts/packages-backend-tests.xml --given-md=artifacts/packages-backend-tests.md --given-html=artifacts/packages-backend-tests.html
```

実行結果

```text
packages/backend/tests/test_quint_policy.py::test_operation_policy[credentials.rotatedTest]　成功
L70 成立　code == step['response']（2回）
```

### 認証方式に応じた手順で期限付きトークンを発行し、利用後は対象の認証情報だけを失効させる。（本人の短期Bearerで承認済みAPI全体を呼べる）

`packages/backend/tests/test_required_credentials.py::test_issue_use_and_retire_credentials[bearer-all]`

結果　成功（0.256 秒）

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
PUT /api/apis/fe69b3953d6041c3a14a6c488abf470a/publication → HTTP 200
POST /api/apis/fe69b3953d6041c3a14a6c488abf470a/publication-decisions → HTTP 200
POST /api/apis/fe69b3953d6041c3a14a6c488abf470a/requests → HTTP 201
POST /api/requests/fe69b3953d6041c3a14a6c488abf470a/finance/sandbox → HTTP 200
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
DELETE /api/keys/93db0c4c616443f2acdb346c6f9cbff3 → HTTP 200
L106 成立　retired.status_code == 200 and retired.json()['revoked']
GET /api/keys → HTTP 200
L108 成立　any((key['id'] == key_id and key['revoked'] for key in keys))
```

### 認証方式に応じた手順で期限付きトークンを発行し、利用後は対象の認証情報だけを失効させる。（共有の短期Bearerを指定のAPIで利用できる）

`packages/backend/tests/test_required_credentials.py::test_issue_use_and_retire_credentials[bearer-project]`

結果　成功（0.276 秒）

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
PUT /api/apis/a1c19ec93c594a51846e2fa02cd5f5da/publication → HTTP 200
POST /api/apis/a1c19ec93c594a51846e2fa02cd5f5da/publication-decisions → HTTP 200
POST /api/apis/a1c19ec93c594a51846e2fa02cd5f5da/requests → HTTP 201
POST /api/requests/a1c19ec93c594a51846e2fa02cd5f5da/finance/sandbox → HTTP 200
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
DELETE /api/keys/dd5a2ed33e9947049e7ca4c2964f1ca5 → HTTP 200
L106 成立　retired.status_code == 200 and retired.json()['revoked']
GET /api/keys → HTTP 200
L108 成立　any((key['id'] == key_id and key['revoked'] for key in keys))
```

### 認証方式に応じた手順で期限付きトークンを発行し、利用後は対象の認証情報だけを失効させる。（アプリと本人の資格で指定のAPIを利用できる）

`packages/backend/tests/test_required_credentials.py::test_issue_use_and_retire_credentials[app-personal]`

結果　成功（0.270 秒）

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
PUT /api/apis/9534dd5e3a15411bb8de69123b0a6f6f/publication → HTTP 200
POST /api/apis/9534dd5e3a15411bb8de69123b0a6f6f/publication-decisions → HTTP 200
POST /api/apis/9534dd5e3a15411bb8de69123b0a6f6f/requests → HTTP 201
POST /api/requests/9534dd5e3a15411bb8de69123b0a6f6f/finance/sandbox → HTTP 200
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
POST /api/credentials/dc4bdcd604b14ea0ac35871121f1cdb8/rotate → HTTP 200
L101 成立　rotated.status_code == 200
L102 成立　rotated.json()['client_secret'] != item['client_secret']
L104 成立　updated_token.status_code == 200 and updated_token.json()['access_token']
DELETE /api/keys/dc4bdcd604b14ea0ac35871121f1cdb8 → HTTP 200
L106 成立　retired.status_code == 200 and retired.json()['revoked']
GET /api/keys → HTTP 200
L108 成立　any((key['id'] == key_id and key['revoked'] for key in keys))
```

### 認証方式に応じた手順で期限付きトークンを発行し、利用後は対象の認証情報だけを失効させる。（共有アプリで指定したメンバーが承認済み操作を利用できる）

`packages/backend/tests/test_required_credentials.py::test_issue_use_and_retire_credentials[app-for-members]`

結果　成功（0.277 秒）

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
PUT /api/apis/3a2e975c322f40959a234373fda28798/publication → HTTP 200
POST /api/apis/3a2e975c322f40959a234373fda28798/publication-decisions → HTTP 200
POST /api/apis/3a2e975c322f40959a234373fda28798/requests → HTTP 201
POST /api/requests/3a2e975c322f40959a234373fda28798/finance/sandbox → HTTP 200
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
POST /api/credentials/3da27e0e181c4d079030f8c9c5f6dee8/rotate → HTTP 200
L101 成立　rotated.status_code == 200
L102 成立　rotated.json()['client_secret'] != item['client_secret']
L104 成立　updated_token.status_code == 200 and updated_token.json()['access_token']
DELETE /api/keys/3da27e0e181c4d079030f8c9c5f6dee8 → HTTP 200
L106 成立　retired.status_code == 200 and retired.json()['revoked']
GET /api/keys → HTTP 200
L108 成立　any((key['id'] == key_id and key['revoked'] for key in keys))
```

### 認証方式に応じた手順で期限付きトークンを発行し、利用後は対象の認証情報だけを失効させる。（プロジェクトのリーダーがシステム認証を発行し、利用者のログインなしで交換できる）

`packages/backend/tests/test_required_credentials.py::test_issue_use_and_retire_credentials[system-project]`

結果　成功（0.271 秒）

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
PUT /api/apis/e413488af80c4055b52a2ae2e6421891/publication → HTTP 200
POST /api/apis/e413488af80c4055b52a2ae2e6421891/publication-decisions → HTTP 200
POST /api/apis/e413488af80c4055b52a2ae2e6421891/requests → HTTP 201
POST /api/requests/e413488af80c4055b52a2ae2e6421891/finance/sandbox → HTTP 200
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
POST /api/credentials/f1f4945cbb704b8cb64baacacb2de61a/rotate → HTTP 200
L101 成立　rotated.status_code == 200
L102 成立　rotated.json()['client_secret'] != item['client_secret']
L104 成立　updated_token.status_code == 200 and updated_token.json()['access_token']
DELETE /api/keys/f1f4945cbb704b8cb64baacacb2de61a → HTTP 200
L106 成立　retired.status_code == 200 and retired.json()['revoked']
GET /api/keys → HTTP 200
L108 成立　any((key['id'] == key_id and key['revoked'] for key in keys))
```


[テスト実行記録（JUnit XML）](%E5%88%A9%E7%94%A8%E8%80%85%E3%81%AF%E3%80%81API%E3%82%92%E4%B8%80%E6%99%82%E7%9A%84%E3%81%AB%E5%91%BC%E3%81%B3%E5%87%BA%E3%81%99%E3%81%A8%E3%81%8D%E3%80%81%E7%9F%AD%E6%9C%9FBearer%E3%82%92%E7%99%BA%E8%A1%8C%E3%81%A7%E3%81%8D%E3%82%8B.xml)
