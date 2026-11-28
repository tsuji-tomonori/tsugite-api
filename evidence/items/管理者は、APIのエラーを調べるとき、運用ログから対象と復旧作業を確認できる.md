# 管理者は、APIのエラーを調べるとき、運用ログから対象と復旧作業を確認できる

判定　合格

対象コミット　`c66f33f9ed94a9463169010544b08d5df02a32fb`

[検証した要件と変更履歴](https://github.com/tsuji-tomonori/tsugite-api/blob/c66f33f9ed94a9463169010544b08d5df02a32fb/docs/requirements/items/%E7%AE%A1%E7%90%86%E8%80%85%E3%81%AF%E3%80%81API%E3%81%AE%E3%82%A8%E3%83%A9%E3%83%BC%E3%82%92%E8%AA%BF%E3%81%B9%E3%82%8B%E3%81%A8%E3%81%8D%E3%80%81%E9%81%8B%E7%94%A8%E3%83%AD%E3%82%B0%E3%81%8B%E3%82%89%E5%AF%BE%E8%B1%A1%E3%81%A8%E5%BE%A9%E6%97%A7%E4%BD%9C%E6%A5%AD%E3%82%92%E7%A2%BA%E8%AA%8D%E3%81%A7%E3%81%8D%E3%82%8B.md)

## 実行したテストと証跡

### 外部名簿が一時的に利用できなければ一覧APIはサービス障害を返し、復旧後に同じページを読める。

`packages/backend/tests/test_required_member_directory.py::test_directory_temporarily_unavailable`

結果　成功（0.200 秒）

実行したコマンド

```sh
/home/runner/work/tsugite-api/tsugite-api/.venv/bin/python -m pytest -q packages/backend/tests --cov --cov-config=pyproject.toml --junitxml=artifacts/packages-backend-tests.xml --given-md=artifacts/packages-backend-tests.md --given-html=artifacts/packages-backend-tests.html
```

実行結果

```text
packages/backend/tests/test_required_member_directory.py::test_directory_temporarily_unavailable　成功
POST /api/demo/admin → HTTP 200
GET /api/members → HTTP 503
L160 成立　failed.status_code == 503 and failed.json()['detail']
GET /api/members → HTTP 200
L162 成立　recovered.status_code == 200 and recovered.json()['items'] == []
```

### HTTPの結果と原因から重要度を決め、対象APIと画面を安全に記録する。（正常に応答した呼び出しを記録する）

`packages/backend/tests/test_request_logs.py::test_http_log[0-200-INFO]`

結果　成功（0.009 秒）

実行したコマンド

```sh
/home/runner/work/tsugite-api/tsugite-api/.venv/bin/python -m pytest -q packages/backend/tests --cov --cov-config=pyproject.toml --junitxml=artifacts/packages-backend-tests.xml --given-md=artifacts/packages-backend-tests.md --given-html=artifacts/packages-backend-tests.html
```

実行結果

```text
packages/backend/tests/test_request_logs.py::test_http_log[0-200-INFO]　成功
GET /api/apis/asset-1 → HTTP 200
L82 成立　entry['status'] == response.status_code == status
L83 成立　entry['level'] == level
L84 成立　entry['asset_id'] == 'asset-1' and entry['route'] == '/api/apis/{key}'
L85 成立　entry['screen'] == 'api' and entry['method'] == 'GET'
L86 成立　entry['actor_id'] == (None if status == 422 else 'actor-1')
L87 成立　entry['request_id'] == response.headers['X-Request-ID']
L88 成立　entry['at'].endswith('+00:00')
L89 成立　'private message' not in json.dumps(entry)
L95 成立　entry['operator_action'] is None
```

### HTTPの結果と原因から重要度を決め、対象APIと画面を安全に記録する。（権限不足の呼び出しを利用者起因に分類する）

`packages/backend/tests/test_request_logs.py::test_http_log[1-403-WARN]`

結果　成功（0.004 秒）

実行したコマンド

```sh
/home/runner/work/tsugite-api/tsugite-api/.venv/bin/python -m pytest -q packages/backend/tests --cov --cov-config=pyproject.toml --junitxml=artifacts/packages-backend-tests.xml --given-md=artifacts/packages-backend-tests.md --given-html=artifacts/packages-backend-tests.html
```

実行結果

```text
packages/backend/tests/test_request_logs.py::test_http_log[1-403-WARN]　成功
GET /api/apis/asset-1 → HTTP 403
L82 成立　entry['status'] == response.status_code == status
L83 成立　entry['level'] == level
L84 成立　entry['asset_id'] == 'asset-1' and entry['route'] == '/api/apis/{key}'
L85 成立　entry['screen'] == 'api' and entry['method'] == 'GET'
L86 成立　entry['actor_id'] == (None if status == 422 else 'actor-1')
L87 成立　entry['request_id'] == response.headers['X-Request-ID']
L88 成立　entry['at'].endswith('+00:00')
L89 成立　'private message' not in json.dumps(entry)
L95 成立　entry['operator_action'] is None
```

### HTTPの結果と原因から重要度を決め、対象APIと画面を安全に記録する。（未処理例外をサーバー障害に分類する）

`packages/backend/tests/test_request_logs.py::test_http_log[2-500-ERROR]`

結果　成功（0.003 秒）

実行したコマンド

```sh
/home/runner/work/tsugite-api/tsugite-api/.venv/bin/python -m pytest -q packages/backend/tests --cov --cov-config=pyproject.toml --junitxml=artifacts/packages-backend-tests.xml --given-md=artifacts/packages-backend-tests.md --given-html=artifacts/packages-backend-tests.html
```

実行結果

```text
packages/backend/tests/test_request_logs.py::test_http_log[2-500-ERROR]　成功
GET /api/apis/asset-1 → HTTP 500
L82 成立　entry['status'] == response.status_code == status
L83 成立　entry['level'] == level
L84 成立　entry['asset_id'] == 'asset-1' and entry['route'] == '/api/apis/{key}'
L85 成立　entry['screen'] == 'api' and entry['method'] == 'GET'
L86 成立　entry['actor_id'] == (None if status == 422 else 'actor-1')
L87 成立　entry['request_id'] == response.headers['X-Request-ID']
L88 成立　entry['at'].endswith('+00:00')
L89 成立　'private message' not in json.dumps(entry)
L95 成立　entry['operator_action'] is None
```

### HTTPの結果と原因から重要度を決め、対象APIと画面を安全に記録する。（保存仕様が壊れたときにデータ修正の手順を残す）

`packages/backend/tests/test_request_logs.py::test_http_log[3-503-CRITICAL]`

結果　成功（0.003 秒）

実行したコマンド

```sh
/home/runner/work/tsugite-api/tsugite-api/.venv/bin/python -m pytest -q packages/backend/tests --cov --cov-config=pyproject.toml --junitxml=artifacts/packages-backend-tests.xml --given-md=artifacts/packages-backend-tests.md --given-html=artifacts/packages-backend-tests.html
```

実行結果

```text
packages/backend/tests/test_request_logs.py::test_http_log[3-503-CRITICAL]　成功
GET /api/apis/asset-1 → HTTP 503
L82 成立　entry['status'] == response.status_code == status
L83 成立　entry['level'] == level
L84 成立　entry['asset_id'] == 'asset-1' and entry['route'] == '/api/apis/{key}'
L85 成立　entry['screen'] == 'api' and entry['method'] == 'GET'
L86 成立　entry['actor_id'] == (None if status == 422 else 'actor-1')
L87 成立　entry['request_id'] == response.headers['X-Request-ID']
L88 成立　entry['at'].endswith('+00:00')
L89 成立　'private message' not in json.dumps(entry)
L91 成立　entry['reason'] == 'invalid_asset_spec'
L92 成立　all((word in entry['operator_action'] for word in ('assets', 'asset_id', 'spec', '復元')))
L93 成立　'assets' not in response.text
```

### HTTPの結果と原因から重要度を決め、対象APIと画面を安全に記録する。（入力値の型が違うときに利用者起因に分類する）

`packages/backend/tests/test_request_logs.py::test_http_log[bad-422-WARN]`

結果　成功（0.003 秒）

実行したコマンド

```sh
/home/runner/work/tsugite-api/tsugite-api/.venv/bin/python -m pytest -q packages/backend/tests --cov --cov-config=pyproject.toml --junitxml=artifacts/packages-backend-tests.xml --given-md=artifacts/packages-backend-tests.md --given-html=artifacts/packages-backend-tests.html
```

実行結果

```text
packages/backend/tests/test_request_logs.py::test_http_log[bad-422-WARN]　成功
GET /api/apis/asset-1 → HTTP 422
L82 成立　entry['status'] == response.status_code == status
L83 成立　entry['level'] == level
L84 成立　entry['asset_id'] == 'asset-1' and entry['route'] == '/api/apis/{key}'
L85 成立　entry['screen'] == 'api' and entry['method'] == 'GET'
L86 成立　entry['actor_id'] == (None if status == 422 else 'actor-1')
L87 成立　entry['request_id'] == response.headers['X-Request-ID']
L88 成立　entry['at'].endswith('+00:00')
L89 成立　'private message' not in json.dumps(entry)
L95 成立　entry['operator_action'] is None
```

### ポータル停止後のCognito障害では、操作した管理者と対象利用者を分けて復旧方法を記録する。

`packages/backend/tests/test_request_logs.py::test_member_partial_deletion`

結果　成功（0.004 秒）

実行したコマンド

```sh
/home/runner/work/tsugite-api/tsugite-api/.venv/bin/python -m pytest -q packages/backend/tests --cov --cov-config=pyproject.toml --junitxml=artifacts/packages-backend-tests.xml --given-md=artifacts/packages-backend-tests.md --given-html=artifacts/packages-backend-tests.html
```

実行結果

```text
packages/backend/tests/test_request_logs.py::test_member_partial_deletion　成功
DELETE /api/members/target-user → HTTP 503
L174 成立　row.deleted and response.status_code == 503
L176 成立　(entry['level'], entry['actor_id'], entry['target_subject_id']) == ('CRITICAL', 'admin', 'target-user')
L181 成立　entry['screen'] == 'members' and 'Cognito' in entry['operator_action']
L182 成立　row.username not in str(entry)
```

### 画面内の入力不備と不具合を区別し、商品と本人の識別子だけを残す。

`packages/frontend/tests/test_screen_logs.py::test_screen_error_context`

結果　成功（0.003 秒）

実行したコマンド

```sh
/home/runner/work/tsugite-api/tsugite-api/.venv/bin/python -m pytest -q packages/frontend/tests --cov --cov-config=pyproject.toml --junitxml=artifacts/packages-frontend-tests.xml --given-md=artifacts/packages-frontend-tests.md --given-html=artifacts/packages-frontend-tests.html
```

実行結果

```text
packages/frontend/tests/test_screen_logs.py::test_screen_error_context　成功
L26 成立　warning['level'] == 'WARN' and error['level'] == 'ERROR'
L27 成立　error['actor_id'] == 'person-1' and error['screen'] == 'edit'
L28 成立　error['asset_id'] == 'product-1' and error['operation'] == 'render'
L29 成立　'private message' not in str(error) + str(warning)
L31 成立　client.window.console.error.call_count == 1
```


[テスト実行記録（JUnit XML）](%E7%AE%A1%E7%90%86%E8%80%85%E3%81%AF%E3%80%81API%E3%81%AE%E3%82%A8%E3%83%A9%E3%83%BC%E3%82%92%E8%AA%BF%E3%81%B9%E3%82%8B%E3%81%A8%E3%81%8D%E3%80%81%E9%81%8B%E7%94%A8%E3%83%AD%E3%82%B0%E3%81%8B%E3%82%89%E5%AF%BE%E8%B1%A1%E3%81%A8%E5%BE%A9%E6%97%A7%E4%BD%9C%E6%A5%AD%E3%82%92%E7%A2%BA%E8%AA%8D%E3%81%A7%E3%81%8D%E3%82%8B.xml)
