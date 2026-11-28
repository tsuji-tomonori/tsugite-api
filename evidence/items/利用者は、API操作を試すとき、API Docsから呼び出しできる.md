# 利用者は、API操作を試すとき、API Docsから呼び出しできる

判定　合格

対象コミット　`c66f33f9ed94a9463169010544b08d5df02a32fb`

[検証した要件と変更履歴](https://github.com/tsuji-tomonori/tsugite-api/blob/c66f33f9ed94a9463169010544b08d5df02a32fb/docs/requirements/items/%E5%88%A9%E7%94%A8%E8%80%85%E3%81%AF%E3%80%81API%E6%93%8D%E4%BD%9C%E3%82%92%E8%A9%A6%E3%81%99%E3%81%A8%E3%81%8D%E3%80%81API%20Docs%E3%81%8B%E3%82%89%E5%91%BC%E3%81%B3%E5%87%BA%E3%81%97%E3%81%A7%E3%81%8D%E3%82%8B.md)

## 実行したテストと証跡

### 参照先のJSONでキーと各値を色分けし、引用符・タグ文字・改行を含む原文を保持する。

`packages/frontend/tests/test_components.py::test_schema_block_preserves_json_tokens`

結果　成功（0.010 秒）

実行したコマンド

```sh
/home/runner/work/tsugite-api/tsugite-api/.venv/bin/python -m pytest -q packages/frontend/tests --cov --cov-config=pyproject.toml --junitxml=artifacts/packages-frontend-tests.xml --given-md=artifacts/packages-frontend-tests.md --given-html=artifacts/packages-frontend-tests.html
```

実行結果

```text
packages/frontend/tests/test_components.py::test_schema_block_preserves_json_tokens　成功
L343 成立　json.dumps(schema, ensure_ascii=False, indent=2) == ''.join((node.data if node.nodeType == node.TEXT_NODE else node.firstChild.data for node in block.childNodes))（2回）
L347 成立　[(span.getAttribute('class'), span.firstChild.data) for span in block.getElementsByTagName('span')] == [('json-key', json.dumps(key, ensure_ascii=False)), ('json-string', json.dumps(value, ensure_ascii=False)), ('json-number', '-1.25e-10'), ('json-boolean', 'true'), ('json-boolean', 'false'), ('json-null', 'null')]（4回）
```

### OpenAPIの型からパス・クエリ・JSONを入力し、選択したキーでHTTPSの送料計算を実行する

`tests/e2e/browser/test_api_docs.py::test_openapi_key_console`

結果　成功（11.669 秒）

OpenAPIの参照を解決した配送見積のパラメータ・入力と応答のスキーマ

![OpenAPIの参照を解決した配送見積のパラメータ・入力と応答のスキーマ](../screenshots/api-docs/specification.png)

```text
ブラウザーのAPI Docsで個人キーを選び、パス・クエリ・JSON本文を入力。HTTPS接続先で受け取った3個に対し1,050円を計算。応答と接続先のリクエストIDを照合し、キー失効後の転送が0件であることを確認。
```

### API Docsの交換フォームで未対応の方式や種別を指定したとき、短期トークンを発行しない。（トークン交換以外の方式は入力エラーとして返す）

`packages/backend/tests/test_required_credentials.py::test_oauth_exchange_form_accepts_only_documented_token_types[different-grant]`

結果　成功（0.182 秒）

実行したコマンド

```sh
/home/runner/work/tsugite-api/tsugite-api/.venv/bin/python -m pytest -q packages/backend/tests --cov --cov-config=pyproject.toml --junitxml=artifacts/packages-backend-tests.xml --given-md=artifacts/packages-backend-tests.md --given-html=artifacts/packages-backend-tests.html
```

実行結果

```text
packages/backend/tests/test_required_credentials.py::test_oauth_exchange_form_accepts_only_documented_token_types[different-grant]　成功
POST /api/demo/consumer → HTTP 200
POST /api/credentials → HTTP 201
L565 成立　issued.status_code == 201
POST /api/credentials/1a2c340f41f14891ad23dc0f8aa0fb98/token-exchange → HTTP 400
L576 成立　invalid.status_code == 400
L577 成立　invalid.json()['error'] == expected_error and invalid.json()['error_description']
L578 成立　'access_token' not in invalid.json()
POST /api/credentials/1a2c340f41f14891ad23dc0f8aa0fb98/token-exchange → HTTP 200
L580 成立　corrected.status_code == 200 and corrected.json()['issued_token_type'] == token_type
```

### API Docsの交換フォームで未対応の方式や種別を指定したとき、短期トークンを発行しない。（交換元の種類にIDトークンを選んだフォームを拒否する）

`packages/backend/tests/test_required_credentials.py::test_oauth_exchange_form_accepts_only_documented_token_types[id-token-kind]`

結果　成功（0.175 秒）

実行したコマンド

```sh
/home/runner/work/tsugite-api/tsugite-api/.venv/bin/python -m pytest -q packages/backend/tests --cov --cov-config=pyproject.toml --junitxml=artifacts/packages-backend-tests.xml --given-md=artifacts/packages-backend-tests.md --given-html=artifacts/packages-backend-tests.html
```

実行結果

```text
packages/backend/tests/test_required_credentials.py::test_oauth_exchange_form_accepts_only_documented_token_types[id-token-kind]　成功
POST /api/demo/consumer → HTTP 200
POST /api/credentials → HTTP 201
L565 成立　issued.status_code == 201
POST /api/credentials/7ce05ac694f340448d78a29ebac5b70a/token-exchange → HTTP 400
L576 成立　invalid.status_code == 400
L577 成立　invalid.json()['error'] == expected_error and invalid.json()['error_description']
L578 成立　'access_token' not in invalid.json()
POST /api/credentials/7ce05ac694f340448d78a29ebac5b70a/token-exchange → HTTP 200
L580 成立　corrected.status_code == 200 and corrected.json()['issued_token_type'] == token_type
```

### API Docsの交換フォームで未対応の方式や種別を指定したとき、短期トークンを発行しない。（アクセストークン以外の応答種別を指定したフォームを拒否する）

`packages/backend/tests/test_required_credentials.py::test_oauth_exchange_form_accepts_only_documented_token_types[unsupported-result]`

結果　成功（0.179 秒）

実行したコマンド

```sh
/home/runner/work/tsugite-api/tsugite-api/.venv/bin/python -m pytest -q packages/backend/tests --cov --cov-config=pyproject.toml --junitxml=artifacts/packages-backend-tests.xml --given-md=artifacts/packages-backend-tests.md --given-html=artifacts/packages-backend-tests.html
```

実行結果

```text
packages/backend/tests/test_required_credentials.py::test_oauth_exchange_form_accepts_only_documented_token_types[unsupported-result]　成功
POST /api/demo/consumer → HTTP 200
POST /api/credentials → HTTP 201
L565 成立　issued.status_code == 201
POST /api/credentials/2416ca83a5c247fda8a72406423ff5d5/token-exchange → HTTP 400
L576 成立　invalid.status_code == 400
L577 成立　invalid.json()['error'] == expected_error and invalid.json()['error_description']
L578 成立　'access_token' not in invalid.json()
POST /api/credentials/2416ca83a5c247fda8a72406423ff5d5/token-exchange → HTTP 200
L580 成立　corrected.status_code == 200 and corrected.json()['issued_token_type'] == token_type
```

### 操作を押すと選択した環境とプロジェクトへ認証付きで送り、応答・照合ID・コピー用curlを表示する。（既存の認証情報を使って短期トークンで実行する）

`packages/frontend/tests/test_required_product_trial.py::test_api_docs_runs_and_copies_curl[existing]`

結果　成功（0.016 秒）

実行したコマンド

```sh
/home/runner/work/tsugite-api/tsugite-api/.venv/bin/python -m pytest -q packages/frontend/tests --cov --cov-config=pyproject.toml --junitxml=artifacts/packages-frontend-tests.xml --given-md=artifacts/packages-frontend-tests.md --given-html=artifacts/packages-frontend-tests.html
```

実行結果

```text
packages/frontend/tests/test_required_product_trial.py::test_api_docs_runs_and_copies_curl[existing]　成功
L151 成立　all((term in output for term in ('HTTP 201', 'trace-17', '在庫登録完了')))
L152 成立　not browser.element('submit').disabled and (not browser.element('trial-audit').hidden)
L155 成立　'ACCESS_TOKEN' in command and 'temporary-example' not in command
L156 成立　'{"stock": 12}' in command
```

### 操作を押すと選択した環境とプロジェクトへ認証付きで送り、応答・照合ID・コピー用curlを表示する。（初回の実行で商品専用の認証情報を発行する）

`packages/frontend/tests/test_required_product_trial.py::test_api_docs_runs_and_copies_curl[first-use]`

結果　成功（0.010 秒）

実行したコマンド

```sh
/home/runner/work/tsugite-api/tsugite-api/.venv/bin/python -m pytest -q packages/frontend/tests --cov --cov-config=pyproject.toml --junitxml=artifacts/packages-frontend-tests.xml --given-md=artifacts/packages-frontend-tests.md --given-html=artifacts/packages-frontend-tests.html
```

実行結果

```text
packages/frontend/tests/test_required_product_trial.py::test_api_docs_runs_and_copies_curl[first-use]　成功
L151 成立　all((term in output for term in ('HTTP 201', 'trace-17', '在庫登録完了')))
L152 成立　not browser.element('submit').disabled and (not browser.element('trial-audit').hidden)
L155 成立　'ACCESS_TOKEN' in command and 'temporary-example' not in command
L156 成立　'{"stock": 12}' in command
```

### OpenAPIの型からパス・クエリ・JSONを入力し、選択したキーでHTTPSの送料計算を実行する

`tests/e2e/browser/test_api_docs.py::test_openapi_key_console`

結果　成功（11.669 秒）

送信中のボタンの右側に文字と同色の砂時計が表示される

![送信中のボタンの右側に文字と同色の砂時計が表示される](../screenshots/api-docs/busy-hourglass.png)

```text
ブラウザーのAPI Docsで個人キーを選び、パス・クエリ・JSON本文を入力。HTTPS接続先で受け取った3個に対し1,050円を計算。応答と接続先のリクエストIDを照合し、キー失効後の転送が0件であることを確認。
```

### OpenAPIの型からパス・クエリ・JSONを入力し、選択したキーでHTTPSの送料計算を実行する

`tests/e2e/browser/test_api_docs.py::test_openapi_key_console`

結果　成功（11.669 秒）

選んだ個人キーでHTTPSの配送見積を呼び出し、3個分の1,050円とリクエストIDを確認

![選んだ個人キーでHTTPSの配送見積を呼び出し、3個分の1,050円とリクエストIDを確認](../screenshots/api-docs/response.png)

```text
ブラウザーのAPI Docsで個人キーを選び、パス・クエリ・JSON本文を入力。HTTPS接続先で受け取った3個に対し1,050円を計算。応答と接続先のリクエストIDを照合し、キー失効後の転送が0件であることを確認。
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

### 承認済み環境だけを表示し、同時実行でも同じ商品の個人認証情報を再利用する。

`packages/frontend/tests/test_api_client.py::test_trial_uses_approved_environments_and_reuses_personal_credential`

結果　成功（0.012 秒）

実行したコマンド

```sh
/home/runner/work/tsugite-api/tsugite-api/.venv/bin/python -m pytest -q packages/frontend/tests --cov --cov-config=pyproject.toml --junitxml=artifacts/packages-frontend-tests.xml --given-md=artifacts/packages-frontend-tests.md --given-html=artifacts/packages-frontend-tests.html
```

実行結果

```text
packages/frontend/tests/test_api_client.py::test_trial_uses_approved_environments_and_reuses_personal_credential　成功
L118 成立　docs.trial_bindings(rights, 'personal-alice') == [(None, 'sandbox', 'finance', 'finance · 検証'), (None, 'staging', 'personal-alice', '個人利用 · 準本番')]（2回）
L130 成立　asyncio.run(call_twice()) == [{'id': 'trial', 'mode': 'bearer'}] * 2
```


[テスト実行記録（JUnit XML）](%E5%88%A9%E7%94%A8%E8%80%85%E3%81%AF%E3%80%81API%E6%93%8D%E4%BD%9C%E3%82%92%E8%A9%A6%E3%81%99%E3%81%A8%E3%81%8D%E3%80%81API%20Docs%E3%81%8B%E3%82%89%E5%91%BC%E3%81%B3%E5%87%BA%E3%81%97%E3%81%A7%E3%81%8D%E3%82%8B.xml)
