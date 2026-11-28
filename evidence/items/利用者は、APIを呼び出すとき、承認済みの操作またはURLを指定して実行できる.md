# 利用者は、APIを呼び出すとき、承認済みの操作またはURLを指定して実行できる

判定　合格

対象コミット　`c66f33f9ed94a9463169010544b08d5df02a32fb`

[検証した要件と変更履歴](https://github.com/tsuji-tomonori/tsugite-api/blob/c66f33f9ed94a9463169010544b08d5df02a32fb/docs/requirements/items/%E5%88%A9%E7%94%A8%E8%80%85%E3%81%AF%E3%80%81API%E3%82%92%E5%91%BC%E3%81%B3%E5%87%BA%E3%81%99%E3%81%A8%E3%81%8D%E3%80%81%E6%89%BF%E8%AA%8D%E6%B8%88%E3%81%BF%E3%81%AE%E6%93%8D%E4%BD%9C%E3%81%BE%E3%81%9F%E3%81%AFURL%E3%82%92%E6%8C%87%E5%AE%9A%E3%81%97%E3%81%A6%E5%AE%9F%E8%A1%8C%E3%81%A7%E3%81%8D%E3%82%8B.md)

## 実行したテストと証跡

### OpenAPIの型からパス・クエリ・JSONを入力し、選択したキーでHTTPSの送料計算を実行する

`tests/e2e/browser/test_api_docs.py::test_openapi_key_console`

結果　成功（11.669 秒）

ログイン中の利用者が承認済みの環境で配送見積を取得

![ログイン中の利用者が承認済みの環境で配送見積を取得](../screenshots/api-docs/console-oauth.png)

```text
ブラウザーのAPI Docsで個人キーを選び、パス・クエリ・JSON本文を入力。HTTPS接続先で受け取った3個に対し1,050円を計算。応答と接続先のリクエストIDを照合し、キー失効後の転送が0件であることを確認。
```

### OpenAPIの型からパス・クエリ・JSONを入力し、選択したキーでHTTPSの送料計算を実行する

`tests/e2e/browser/test_api_docs.py::test_openapi_key_console`

結果　成功（11.669 秒）

手入力したURLからの応答とHTTPステータスを表示

![手入力したURLからの応答とHTTPステータスを表示](../screenshots/api-docs/console-url.png)

```text
ブラウザーのAPI Docsで個人キーを選び、パス・クエリ・JSON本文を入力。HTTPS接続先で受け取った3個に対し1,050円を計算。応答と接続先のリクエストIDを照合し、キー失効後の転送が0件であることを確認。
```

### URL直接指定では入力したヘッダーと本文だけを使い、Cookieとリダイレクトを無効にする。

`packages/frontend/tests/test_api_client.py::test_manual_request_uses_only_entered_headers`

結果　成功（0.005 秒）

実行したコマンド

```sh
/home/runner/work/tsugite-api/tsugite-api/.venv/bin/python -m pytest -q packages/frontend/tests --cov --cov-config=pyproject.toml --junitxml=artifacts/packages-frontend-tests.xml --given-md=artifacts/packages-frontend-tests.md --given-html=artifacts/packages-frontend-tests.html
```

実行結果

```text
packages/frontend/tests/test_api_client.py::test_manual_request_uses_only_entered_headers　成功
L173 成立　output.textContent == 'HTTP 409\n重複'
L174 成立　button.disabled is False
```

### 利用権の操作列を再生し、取消や別環境では接続先への転送が起きない。（形式仕様の操作と期待状態を照合する。）

`packages/backend/tests/test_quint_grants.py::test_grant_history[grants.closedTest]`

結果　成功（0.418 秒）

実行したコマンド

```sh
/home/runner/work/tsugite-api/tsugite-api/.venv/bin/python -m pytest -q packages/backend/tests --cov --cov-config=pyproject.toml --junitxml=artifacts/packages-backend-tests.xml --given-md=artifacts/packages-backend-tests.md --given-html=artifacts/packages-backend-tests.html
```

実行結果

```text
packages/backend/tests/test_quint_grants.py::test_grant_history[grants.closedTest]　成功
POST /api/demo/provider → HTTP 200
POST /api/demo/consumer → HTTP 200
POST /api/apis → HTTP 201（2回）
PUT /api/apis/2dc2c21cdda0481e866e9d5925e86731/publication → HTTP 200（2回）
POST /api/demo/admin → HTTP 200（2回）
POST /api/apis/2dc2c21cdda0481e866e9d5925e86731/publication-decisions → HTTP 200
PUT /api/apis/ff765861adf349b297a52bbf3c80dd8b/publication → HTTP 200
POST /api/apis/ff765861adf349b297a52bbf3c80dd8b/publication-decisions → HTTP 200
POST /api/credentials → HTTP 201
POST /api/apis/2dc2c21cdda0481e866e9d5925e86731/requests → HTTP 201
L55 成立　resp.status_code == step['response']（4回）
L56 成立　upstream.call_count - before == int(step['forwarded'])（4回）
GET /api/requests → HTTP 200（4回）
L59 成立　(row['status'] if row else 'absent') == step['status']（4回）
L62 成立　portal.get(url, headers=owner).raise_for_status().json()['published'] == step['listed']（4回）
GET /api/apis/2dc2c21cdda0481e866e9d5925e86731 → HTTP 200（4回）
POST /api/requests/2dc2c21cdda0481e866e9d5925e86731/finance/sandbox → HTTP 200
POST /api/apis/2dc2c21cdda0481e866e9d5925e86731/requests → HTTP 409
```

### 利用権の操作列を再生し、取消や別環境では接続先への転送が起きない。（形式仕様の操作と期待状態を照合する。）

`packages/backend/tests/test_quint_grants.py::test_grant_history[grants.lifecycleTest]`

結果　成功（0.519 秒）

実行したコマンド

```sh
/home/runner/work/tsugite-api/tsugite-api/.venv/bin/python -m pytest -q packages/backend/tests --cov --cov-config=pyproject.toml --junitxml=artifacts/packages-backend-tests.xml --given-md=artifacts/packages-backend-tests.md --given-html=artifacts/packages-backend-tests.html
```

実行結果

```text
packages/backend/tests/test_quint_grants.py::test_grant_history[grants.lifecycleTest]　成功
POST /api/demo/provider → HTTP 200
POST /api/demo/consumer → HTTP 200
POST /api/apis → HTTP 201（2回）
PUT /api/apis/e8ad22171c2f435588b1e2b778566997/publication → HTTP 200（2回）
POST /api/demo/admin → HTTP 200（2回）
POST /api/apis/e8ad22171c2f435588b1e2b778566997/publication-decisions → HTTP 200
PUT /api/apis/7febb06a7c40400ca7df11c95e0cef18/publication → HTTP 200
POST /api/apis/7febb06a7c40400ca7df11c95e0cef18/publication-decisions → HTTP 200
POST /api/credentials → HTTP 201
POST /api/apis/e8ad22171c2f435588b1e2b778566997/requests → HTTP 201
L55 成立　resp.status_code == step['response']（8回）
L56 成立　upstream.call_count - before == int(step['forwarded'])（8回）
GET /api/requests → HTTP 200（8回）
L59 成立　(row['status'] if row else 'absent') == step['status']（8回）
L62 成立　portal.get(url, headers=owner).raise_for_status().json()['published'] == step['listed']（8回）
GET /api/apis/e8ad22171c2f435588b1e2b778566997 → HTTP 200（8回）
GET /api/invoke/e8ad22171c2f435588b1e2b778566997/sandbox/finance/items → HTTP 403（2回）
POST /api/requests/e8ad22171c2f435588b1e2b778566997/finance/sandbox → HTTP 200（2回）
GET /api/invoke/e8ad22171c2f435588b1e2b778566997/sandbox/finance/items → HTTP 200（2回）
```

### 利用権の操作列を再生し、取消や別環境では接続先への転送が起きない。（形式仕様の操作と期待状態を照合する。）

`packages/backend/tests/test_quint_grants.py::test_grant_history[grants.reapplyTest]`

結果　成功（0.536 秒）

実行したコマンド

```sh
/home/runner/work/tsugite-api/tsugite-api/.venv/bin/python -m pytest -q packages/backend/tests --cov --cov-config=pyproject.toml --junitxml=artifacts/packages-backend-tests.xml --given-md=artifacts/packages-backend-tests.md --given-html=artifacts/packages-backend-tests.html
```

実行結果

```text
packages/backend/tests/test_quint_grants.py::test_grant_history[grants.reapplyTest]　成功
POST /api/demo/provider → HTTP 200
POST /api/demo/consumer → HTTP 200
POST /api/apis → HTTP 201（2回）
PUT /api/apis/055b27e79a514c098cfb059b36f14880/publication → HTTP 200
POST /api/demo/admin → HTTP 200（2回）
POST /api/apis/055b27e79a514c098cfb059b36f14880/publication-decisions → HTTP 200
PUT /api/apis/4039b4a4fbc04ca89f5d60fdabf3fb7f/publication → HTTP 200
POST /api/apis/4039b4a4fbc04ca89f5d60fdabf3fb7f/publication-decisions → HTTP 200
POST /api/credentials → HTTP 201
POST /api/apis/055b27e79a514c098cfb059b36f14880/requests → HTTP 201（4回）
L55 成立　resp.status_code == step['response']（10回）
L56 成立　upstream.call_count - before == int(step['forwarded'])（10回）
GET /api/requests → HTTP 200（10回）
L59 成立　(row['status'] if row else 'absent') == step['status']（10回）
L62 成立　portal.get(url, headers=owner).raise_for_status().json()['published'] == step['listed']（10回）
GET /api/apis/055b27e79a514c098cfb059b36f14880 → HTTP 200（10回）
POST /api/apis/055b27e79a514c098cfb059b36f14880/requests → HTTP 409
POST /api/requests/055b27e79a514c098cfb059b36f14880/finance/sandbox → HTTP 200（4回）
POST /api/requests/055b27e79a514c098cfb059b36f14880/finance/sandbox → HTTP 409
```

### 利用権の操作列を再生し、取消や別環境では接続先への転送が起きない。（形式仕様の操作と期待状態を照合する。）

`packages/backend/tests/test_quint_grants.py::test_grant_history[grants.scopeTest]`

結果　成功（0.466 秒）

実行したコマンド

```sh
/home/runner/work/tsugite-api/tsugite-api/.venv/bin/python -m pytest -q packages/backend/tests --cov --cov-config=pyproject.toml --junitxml=artifacts/packages-backend-tests.xml --given-md=artifacts/packages-backend-tests.md --given-html=artifacts/packages-backend-tests.html
```

実行結果

```text
packages/backend/tests/test_quint_grants.py::test_grant_history[grants.scopeTest]　成功
POST /api/demo/provider → HTTP 200
POST /api/demo/consumer → HTTP 200
POST /api/apis → HTTP 201（2回）
PUT /api/apis/9cda0497e0c4485aa7820b794d343e67/publication → HTTP 200
POST /api/demo/admin → HTTP 200（2回）
POST /api/apis/9cda0497e0c4485aa7820b794d343e67/publication-decisions → HTTP 200
PUT /api/apis/90314eb9d192434eae496c472a3a63ad/publication → HTTP 200
POST /api/apis/90314eb9d192434eae496c472a3a63ad/publication-decisions → HTTP 200
POST /api/credentials → HTTP 201
POST /api/apis/9cda0497e0c4485aa7820b794d343e67/requests → HTTP 201
L55 成立　resp.status_code == step['response']（6回）
L56 成立　upstream.call_count - before == int(step['forwarded'])（6回）
GET /api/requests → HTTP 200（6回）
L59 成立　(row['status'] if row else 'absent') == step['status']（6回）
L62 成立　portal.get(url, headers=owner).raise_for_status().json()['published'] == step['listed']（6回）
GET /api/apis/9cda0497e0c4485aa7820b794d343e67 → HTTP 200（6回）
POST /api/requests/9cda0497e0c4485aa7820b794d343e67/finance/sandbox → HTTP 200
GET /api/invoke/9cda0497e0c4485aa7820b794d343e67/sandbox/finance/items → HTTP 200
GET /api/invoke/9cda0497e0c4485aa7820b794d343e67/production/finance/items → HTTP 403
GET /api/invoke/9cda0497e0c4485aa7820b794d343e67/sandbox/supply/items → HTTP 403
GET /api/invoke/90314eb9d192434eae496c472a3a63ad/sandbox/finance/items → HTTP 403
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

### クライアントには承認商品と操作の選択肢があり、手動URL送信用の独立した入力欄もある。

`packages/frontend/tests/test_required_product_views.py::test_console_shows_approved_operations_and_manual_url`

結果　成功（0.008 秒）

実行したコマンド

```sh
/home/runner/work/tsugite-api/tsugite-api/.venv/bin/python -m pytest -q packages/frontend/tests --cov --cov-config=pyproject.toml --junitxml=artifacts/packages-frontend-tests.xml --given-md=artifacts/packages-frontend-tests.md --given-html=artifacts/packages-frontend-tests.html
```

実行結果

```text
packages/frontend/tests/test_required_product_views.py::test_console_shows_approved_operations_and_manual_url　成功
L335 成立　choices(control(doc, 'select', 'console-asset')) == ['', 's1']
L336 成立　choices(control(doc, 'select', 'console-operation')) == ['GET /items', 'GET /items/{sku}']
L338 成立　{'GET', 'POST', 'PATCH', 'DELETE'} <= set(methods)
L344 成立　control(doc, tag, identifier)（3回）
```


[テスト実行記録（JUnit XML）](%E5%88%A9%E7%94%A8%E8%80%85%E3%81%AF%E3%80%81API%E3%82%92%E5%91%BC%E3%81%B3%E5%87%BA%E3%81%99%E3%81%A8%E3%81%8D%E3%80%81%E6%89%BF%E8%AA%8D%E6%B8%88%E3%81%BF%E3%81%AE%E6%93%8D%E4%BD%9C%E3%81%BE%E3%81%9F%E3%81%AFURL%E3%82%92%E6%8C%87%E5%AE%9A%E3%81%97%E3%81%A6%E5%AE%9F%E8%A1%8C%E3%81%A7%E3%81%8D%E3%82%8B.xml)
