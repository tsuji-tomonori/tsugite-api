# 提供者は、APIを出品するとき、下書きを登録できる

判定　合格

対象コミット　`86aa7c5c300b29fc17750d2fe1b6a5484e6a6c82`

[検証した要件と変更履歴](https://github.com/tsuji-tomonori/tsugite-api/blob/86aa7c5c300b29fc17750d2fe1b6a5484e6a6c82/docs/requirements/items/%E6%8F%90%E4%BE%9B%E8%80%85%E3%81%AF%E3%80%81API%E3%82%92%E5%87%BA%E5%93%81%E3%81%99%E3%82%8B%E3%81%A8%E3%81%8D%E3%80%81%E4%B8%8B%E6%9B%B8%E3%81%8D%E3%82%92%E7%99%BB%E9%8C%B2%E3%81%A7%E3%81%8D%E3%82%8B.md)

## 実行したテストと証跡

### デモの提供者と利用者が公開・申請・承認・実行・権限取消を画面で完了できる

`tests/e2e/browser/test_portal.py::test_user_flow`

結果　成功（17.867 秒）

提供者が保存した公開前の下書き

![提供者が保存した公開前の下書き](../screenshots/demo/draft.png)

### 接続確認の後、呼び出し情報をLambdaへ渡して応答を返す

`packages/backend/tests/test_integrations.py::test_lambda_adapter`

結果　成功（0.002 秒）

実行したコマンド

```sh
/home/runner/work/tsugite-api/tsugite-api/.venv/bin/python -m pytest -q packages/backend/tests --cov --cov-config=pyproject.toml --junitxml=artifacts/packages-backend-tests.xml --given-md=artifacts/packages-backend-tests.md --given-html=artifacts/packages-backend-tests.html
```

実行結果

```text
packages/backend/tests/test_integrations.py::test_lambda_adapter　成功
L35 成立　calls[0]['InvocationType'] == 'DryRun'
L36 成立　json.loads(calls[1]['Payload'])['rawPath'] == '/items'
L37 成立　reply.status_code == 200 and json.loads(bytes(reply.body))['ok']
```

### クエリと認証情報を保持してHTTPSの接続先に転送する

`packages/backend/tests/test_integrations.py::test_https_adapter`

結果　成功（0.001 秒）

実行したコマンド

```sh
/home/runner/work/tsugite-api/tsugite-api/.venv/bin/python -m pytest -q packages/backend/tests --cov --cov-config=pyproject.toml --junitxml=artifacts/packages-backend-tests.xml --given-md=artifacts/packages-backend-tests.md --given-html=artifacts/packages-backend-tests.html
```

実行結果

```text
packages/backend/tests/test_integrations.py::test_https_adapter　成功
HEAD /v1 → HTTP 200
POST /v1/items → HTTP 200
L65 成立　sent[0].method == 'HEAD'
L66 成立　sent[1].url.params.get_list('x') == ['1', '2']
L67 成立　sent[1].url.path == '/v1/items' and sent[1].headers['authorization'] == 'Bearer unit-test-only'（9回）
L70 成立　reply.status_code == 200
```

### 接続確認の後、呼び出し情報をLambdaへ渡して応答を返す

`packages/backend/tests/test_integrations.py::test_lambda_adapter`

結果　成功（0.002 秒）

実行したコマンド

```sh
/home/runner/work/tsugite-api/tsugite-api/.venv/bin/python -m pytest -q packages/backend/tests --cov --cov-config=pyproject.toml --junitxml=artifacts/packages-backend-tests.xml --given-md=artifacts/packages-backend-tests.md --given-html=artifacts/packages-backend-tests.html
```

実行結果

```text
packages/backend/tests/test_integrations.py::test_lambda_adapter　成功
L35 成立　calls[0]['InvocationType'] == 'DryRun'
L36 成立　json.loads(calls[1]['Payload'])['rawPath'] == '/items'
L37 成立　reply.status_code == 200 and json.loads(bytes(reply.body))['ok']
```

### クエリと認証情報を保持してHTTPSの接続先に転送する

`packages/backend/tests/test_integrations.py::test_https_adapter`

結果　成功（0.001 秒）

実行したコマンド

```sh
/home/runner/work/tsugite-api/tsugite-api/.venv/bin/python -m pytest -q packages/backend/tests --cov --cov-config=pyproject.toml --junitxml=artifacts/packages-backend-tests.xml --given-md=artifacts/packages-backend-tests.md --given-html=artifacts/packages-backend-tests.html
```

実行結果

```text
packages/backend/tests/test_integrations.py::test_https_adapter　成功
HEAD /v1 → HTTP 200
POST /v1/items → HTTP 200
L65 成立　sent[0].method == 'HEAD'
L66 成立　sent[1].url.params.get_list('x') == ['1', '2']
L67 成立　sent[1].url.path == '/v1/items' and sent[1].headers['authorization'] == 'Bearer unit-test-only'（9回）
L70 成立　reply.status_code == 200
```

### 名称変更では利用権を保持し、構造変更・削除では公開と既存の権利を終了する。（形式仕様の操作と期待状態を照合する。）

`packages/backend/tests/test_quint_grants.py::test_product_history[products.deleteTest]`

結果　成功（0.687 秒）

実行したコマンド

```sh
/home/runner/work/tsugite-api/tsugite-api/.venv/bin/python -m pytest -q packages/backend/tests --cov --cov-config=pyproject.toml --junitxml=artifacts/packages-backend-tests.xml --given-md=artifacts/packages-backend-tests.md --given-html=artifacts/packages-backend-tests.html
```

実行結果

```text
packages/backend/tests/test_quint_grants.py::test_product_history[products.deleteTest]　成功
POST /api/demo/provider → HTTP 200
POST /api/demo/consumer → HTTP 200
POST /api/apis → HTTP 201
GET /api/apis/6267c1632c7744b780c6cb12c812459f → HTTP 200（6回）
L166 成立　(product.published, bool(product.removed_at)) == (step['listed'], step['removed'])（6回）
L167 成立　(right.status if right else 'absent') == step['status']（6回）
PUT /api/apis/6267c1632c7744b780c6cb12c812459f/publication → HTTP 200
L132 成立　pending.json()['publication_stage'] == 'admin'
POST /api/demo/admin → HTTP 200
POST /api/apis/6267c1632c7744b780c6cb12c812459f/publication-decisions → HTTP 200
POST /api/apis/6267c1632c7744b780c6cb12c812459f/requests → HTTP 201
POST /api/requests/6267c1632c7744b780c6cb12c812459f/finance/sandbox → HTTP 200
DELETE /api/apis/6267c1632c7744b780c6cb12c812459f → HTTP 200
```

### 名称変更では利用権を保持し、構造変更・削除では公開と既存の権利を終了する。（形式仕様の操作と期待状態を照合する。）

`packages/backend/tests/test_quint_grants.py::test_product_history[products.editTest]`

結果　成功（0.267 秒）

実行したコマンド

```sh
/home/runner/work/tsugite-api/tsugite-api/.venv/bin/python -m pytest -q packages/backend/tests --cov --cov-config=pyproject.toml --junitxml=artifacts/packages-backend-tests.xml --given-md=artifacts/packages-backend-tests.md --given-html=artifacts/packages-backend-tests.html
```

実行結果

```text
packages/backend/tests/test_quint_grants.py::test_product_history[products.editTest]　成功
POST /api/demo/provider → HTTP 200
POST /api/demo/consumer → HTTP 200
POST /api/apis → HTTP 201
GET /api/apis/2b624e73594746b49c1dacc6e8742bbd → HTTP 200（7回）
L166 成立　(product.published, bool(product.removed_at)) == (step['listed'], step['removed'])（7回）
L167 成立　(right.status if right else 'absent') == step['status']（7回）
PUT /api/apis/2b624e73594746b49c1dacc6e8742bbd/publication → HTTP 200
L132 成立　pending.json()['publication_stage'] == 'admin'
POST /api/demo/admin → HTTP 200
POST /api/apis/2b624e73594746b49c1dacc6e8742bbd/publication-decisions → HTTP 200
POST /api/apis/2b624e73594746b49c1dacc6e8742bbd/requests → HTTP 201
POST /api/requests/2b624e73594746b49c1dacc6e8742bbd/finance/sandbox → HTTP 200
PUT /api/apis/2b624e73594746b49c1dacc6e8742bbd → HTTP 200（2回）
```

### 名称変更では利用権を保持し、構造変更・削除では公開と既存の権利を終了する。（形式仕様の操作と期待状態を照合する。）

`packages/backend/tests/test_quint_grants.py::test_product_history[products.pendingEditTest]`

結果　成功（0.220 秒）

実行したコマンド

```sh
/home/runner/work/tsugite-api/tsugite-api/.venv/bin/python -m pytest -q packages/backend/tests --cov --cov-config=pyproject.toml --junitxml=artifacts/packages-backend-tests.xml --given-md=artifacts/packages-backend-tests.md --given-html=artifacts/packages-backend-tests.html
```

実行結果

```text
packages/backend/tests/test_quint_grants.py::test_product_history[products.pendingEditTest]　成功
POST /api/demo/provider → HTTP 200
POST /api/demo/consumer → HTTP 200
POST /api/apis → HTTP 201
GET /api/apis/8cc4f2eaf03241b38faea6031b603c34 → HTTP 200（5回）
L166 成立　(product.published, bool(product.removed_at)) == (step['listed'], step['removed'])（5回）
L167 成立　(right.status if right else 'absent') == step['status']（5回）
PUT /api/apis/8cc4f2eaf03241b38faea6031b603c34/publication → HTTP 200
L132 成立　pending.json()['publication_stage'] == 'admin'
POST /api/demo/admin → HTTP 200
POST /api/apis/8cc4f2eaf03241b38faea6031b603c34/publication-decisions → HTTP 200
POST /api/apis/8cc4f2eaf03241b38faea6031b603c34/requests → HTTP 201
PUT /api/apis/8cc4f2eaf03241b38faea6031b603c34 → HTTP 200
```


[テスト実行記録（JUnit XML）](%E6%8F%90%E4%BE%9B%E8%80%85%E3%81%AF%E3%80%81API%E3%82%92%E5%87%BA%E5%93%81%E3%81%99%E3%82%8B%E3%81%A8%E3%81%8D%E3%80%81%E4%B8%8B%E6%9B%B8%E3%81%8D%E3%82%92%E7%99%BB%E9%8C%B2%E3%81%A7%E3%81%8D%E3%82%8B.xml)
