# 利用者は、利用権が有効なとき、APIを呼び出すことができる

判定　合格

対象コミット　`86aa7c5c300b29fc17750d2fe1b6a5484e6a6c82`

[検証した要件と変更履歴](https://github.com/tsuji-tomonori/tsugite-api/blob/86aa7c5c300b29fc17750d2fe1b6a5484e6a6c82/docs/requirements/items/%E5%88%A9%E7%94%A8%E8%80%85%E3%81%AF%E3%80%81%E5%88%A9%E7%94%A8%E6%A8%A9%E3%81%8C%E6%9C%89%E5%8A%B9%E3%81%AA%E3%81%A8%E3%81%8D%E3%80%81API%E3%82%92%E5%91%BC%E3%81%B3%E5%87%BA%E3%81%99%E3%81%93%E3%81%A8%E3%81%8C%E3%81%A7%E3%81%8D%E3%82%8B.md)

## 実行したテストと証跡

### デモの提供者と利用者が公開・申請・承認・実行・権限取消を画面で完了できる

`tests/e2e/browser/test_portal.py::test_user_flow`

結果　成功（17.867 秒）

SKUを指定し、API Docs内で短期認証を発行して得たHTTPステータスと応答本文

![SKUを指定し、API Docs内で短期認証を発行して得たHTTPステータスと応答本文](../screenshots/demo/06-invoked.png)

### 承認した呼び出しを接続先へ転送し、権限取消後は遮断する（検証環境の在庫を照会する）

`tests/e2e/aws/test_portal.py::test_approved_calls_reach_upstream[cognito-lambda-staging]`

結果　成功（2.031 秒）

実行したコマンド

```sh
/home/runner/work/tsugite-api/tsugite-api/.venv/bin/python -m pytest -q tests/e2e/aws --junitxml=artifacts/aws-emulator.xml
```

実行結果

```text
tests/e2e/aws/test_portal.py::test_approved_calls_reach_upstream[cognito-lambda-staging]　成功
却下後 GET 403 → invoke.denied（6a73ebcac1434048a222622d8c8ecd7c）。再申請・承認後 GET 200 → invoke.start / invoke.end（aebb8d6f955544a18bd64e2d0fa30241）。両IDをHTTPアクセスログの同一ステータスと照合。
GET /api/me → HTTP 200
L217 成立　result.status_code == 200
L219 成立　result.json()['projects'] == ['finance']
POST /api/apis → HTTP 201
L234 成立　result.status_code == 201
PUT /api/apis/08da3e4ef27f410fb801b3a7815d1a7b/publication → HTTP 200
POST /api/apis/08da3e4ef27f410fb801b3a7815d1a7b/publication-decisions → HTTP 200
L238 成立　result.status_code == 200
POST /api/apis/08da3e4ef27f410fb801b3a7815d1a7b/requests → HTTP 201（2回）
L241 成立　result.status_code == 201
POST /api/credentials → HTTP 201
L246 成立　api.get(path, headers=invoker).status_code == 403
GET /api/invoke/08da3e4ef27f410fb801b3a7815d1a7b/staging/finance/items → HTTP 403（3回）
POST /api/requests/08da3e4ef27f410fb801b3a7815d1a7b/finance/staging → HTTP 200（3回）
L251 成立　rejected.status_code == 403
GET /api/audit → HTTP 200（2回）
L256 成立　[(e['action'], e['detail']) for e in denied] == [('invoke.denied', '403')]
L262 成立　api.post(decide, headers=user, json=approval).status_code == 403
POST /api/requests/08da3e4ef27f410fb801b3a7815d1a7b/finance/staging → HTTP 403
L264 成立　result.status_code == 200
L266 成立　api.get(path.replace('/finance/', '/supply/'), headers=invoker).status_code == 403
GET /api/invoke/08da3e4ef27f410fb801b3a7815d1a7b/staging/supply/items → HTTP 403
L268 成立　api.get(f'invoke/{key}/{other}/finance/items', headers=invoker).status_code == 403
GET /api/invoke/08da3e4ef27f410fb801b3a7815d1a7b/production/finance/items → HTTP 403
GET /api/invoke/08da3e4ef27f410fb801b3a7815d1a7b/staging/finance/items → HTTP 200
L270 成立　call.status_code == 200
L271 成立　call.json() == {'items': [{'sku': 'TS-01', 'stock': 12}]}
L273 成立　api.get(path + '/TS-01', headers=invoker).raise_for_status().json() == {'sku': 'TS-01', 'stock': 12}（2回）
GET /api/invoke/08da3e4ef27f410fb801b3a7815d1a7b/staging/finance/items/TS-01 → HTTP 200
GET /api/invoke/08da3e4ef27f410fb801b3a7815d1a7b/staging/finance/items/UNKNOWN → HTTP 404
L278 成立　missing.status_code == 404
L279 成立　missing.json() == {'message': '商品が見つかりません'}
L285 成立　{e['action'] for e in audit} == {'invoke.start', 'invoke.end'}
L287 成立　(e['actor'], e['asset_id'], e['environment'], e['project']) == ('batch' if identity == 'machine' else user_id, key, environment, 'finance')（4回）
L293 成立　datetime.fromisoformat(e['at'])（2回）
L295 成立　api.post(decide, headers=owner, json=revoke).status_code == 200
L296 成立　api.get(path, headers=invoker).status_code == 403
L300 成立　len(matches) == 1（2回）
L301 成立　(matches[0]['status'], matches[0]['method']) == (response.status_code, 'GET')（2回）
L302 成立　datetime.fromisoformat(matches[0]['at']).tzinfo（2回）
L303 成立　matches[0]['operation'] == ('/items' if response.is_success else None)（2回）
L304 成立　matches[0]['level'] == ('INFO' if response.is_success else 'WARN')（2回）
L305 成立　matches[0]['source'] == 'api'（2回）
L306 成立　set(matches[0]) == {'event', 'at', 'route', 'operation', 'method', 'request_id', 'status', 'source', 'level', 'reason', 'screen', 'actor_id', 'target_subject_id', 'asset_id', 'operator_action'}（2回）
```

### 承認した呼び出しを接続先へ転送し、権限取消後は遮断する（本番環境の在庫を照会する）

`tests/e2e/aws/test_portal.py::test_approved_calls_reach_upstream[cognito-lambda-production]`

結果　成功（1.975 秒）

実行したコマンド

```sh
/home/runner/work/tsugite-api/tsugite-api/.venv/bin/python -m pytest -q tests/e2e/aws --junitxml=artifacts/aws-emulator.xml
```

実行結果

```text
tests/e2e/aws/test_portal.py::test_approved_calls_reach_upstream[cognito-lambda-production]　成功
却下後 GET 403 → invoke.denied（fb5d509378c649df9e9ae1f1a8d050a5）。再申請・承認後 GET 200 → invoke.start / invoke.end（6520842dd2d34c19818d5a87d4af91c2）。両IDをHTTPアクセスログの同一ステータスと照合。
GET /api/me → HTTP 200
L217 成立　result.status_code == 200
L219 成立　result.json()['projects'] == ['finance']
POST /api/apis → HTTP 201
L234 成立　result.status_code == 201
PUT /api/apis/856070f2f1b24cf297d218c2b2dcc086/publication → HTTP 200
POST /api/apis/856070f2f1b24cf297d218c2b2dcc086/publication-decisions → HTTP 200
L238 成立　result.status_code == 200
POST /api/apis/856070f2f1b24cf297d218c2b2dcc086/requests → HTTP 201（2回）
L241 成立　result.status_code == 201
POST /api/credentials → HTTP 201
L246 成立　api.get(path, headers=invoker).status_code == 403
GET /api/invoke/856070f2f1b24cf297d218c2b2dcc086/production/finance/items → HTTP 403（3回）
POST /api/requests/856070f2f1b24cf297d218c2b2dcc086/finance/production → HTTP 200（3回）
L251 成立　rejected.status_code == 403
GET /api/audit → HTTP 200（2回）
L256 成立　[(e['action'], e['detail']) for e in denied] == [('invoke.denied', '403')]
L262 成立　api.post(decide, headers=user, json=approval).status_code == 403
POST /api/requests/856070f2f1b24cf297d218c2b2dcc086/finance/production → HTTP 403
L264 成立　result.status_code == 200
L266 成立　api.get(path.replace('/finance/', '/supply/'), headers=invoker).status_code == 403
GET /api/invoke/856070f2f1b24cf297d218c2b2dcc086/production/supply/items → HTTP 403
L268 成立　api.get(f'invoke/{key}/{other}/finance/items', headers=invoker).status_code == 403
GET /api/invoke/856070f2f1b24cf297d218c2b2dcc086/sandbox/finance/items → HTTP 403
GET /api/invoke/856070f2f1b24cf297d218c2b2dcc086/production/finance/items → HTTP 200
L270 成立　call.status_code == 200
L271 成立　call.json() == {'items': [{'sku': 'TS-01', 'stock': 12}]}
L273 成立　api.get(path + '/TS-01', headers=invoker).raise_for_status().json() == {'sku': 'TS-01', 'stock': 12}（2回）
GET /api/invoke/856070f2f1b24cf297d218c2b2dcc086/production/finance/items/TS-01 → HTTP 200
GET /api/invoke/856070f2f1b24cf297d218c2b2dcc086/production/finance/items/UNKNOWN → HTTP 404
L278 成立　missing.status_code == 404
L279 成立　missing.json() == {'message': '商品が見つかりません'}
L285 成立　{e['action'] for e in audit} == {'invoke.start', 'invoke.end'}
L287 成立　(e['actor'], e['asset_id'], e['environment'], e['project']) == ('batch' if identity == 'machine' else user_id, key, environment, 'finance')（4回）
L293 成立　datetime.fromisoformat(e['at'])（2回）
L295 成立　api.post(decide, headers=owner, json=revoke).status_code == 200
L296 成立　api.get(path, headers=invoker).status_code == 403
L300 成立　len(matches) == 1（2回）
L301 成立　(matches[0]['status'], matches[0]['method']) == (response.status_code, 'GET')（2回）
L302 成立　datetime.fromisoformat(matches[0]['at']).tzinfo（2回）
L303 成立　matches[0]['operation'] == ('/items' if response.is_success else None)（2回）
L304 成立　matches[0]['level'] == ('INFO' if response.is_success else 'WARN')（2回）
L305 成立　matches[0]['source'] == 'api'（2回）
L306 成立　set(matches[0]) == {'event', 'at', 'route', 'operation', 'method', 'request_id', 'status', 'source', 'level', 'reason', 'screen', 'actor_id', 'target_subject_id', 'asset_id', 'operator_action'}（2回）
```

### 承認した呼び出しを接続先へ転送し、権限取消後は遮断する（利用者がLambdaへ接続する）

`tests/e2e/aws/test_portal.py::test_approved_calls_reach_upstream[cognito-lambda]`

結果　成功（1.810 秒）

実行したコマンド

```sh
/home/runner/work/tsugite-api/tsugite-api/.venv/bin/python -m pytest -q tests/e2e/aws --junitxml=artifacts/aws-emulator.xml
```

実行結果

```text
tests/e2e/aws/test_portal.py::test_approved_calls_reach_upstream[cognito-lambda]　成功
却下後 GET 403 → invoke.denied（e17e564c4f294ab5bfd16207d7c445b4）。再申請・承認後 GET 200 → invoke.start / invoke.end（0aa22a5bf2274ab6aafe89f245e7bb53）。両IDをHTTPアクセスログの同一ステータスと照合。
GET /api/me → HTTP 200
L217 成立　result.status_code == 200
L219 成立　result.json()['projects'] == ['finance']
POST /api/apis → HTTP 201
L234 成立　result.status_code == 201
PUT /api/apis/9866475e47a74ecf8101d79005a023b1/publication → HTTP 200
POST /api/apis/9866475e47a74ecf8101d79005a023b1/publication-decisions → HTTP 200
L238 成立　result.status_code == 200
POST /api/apis/9866475e47a74ecf8101d79005a023b1/requests → HTTP 201（2回）
L241 成立　result.status_code == 201
POST /api/credentials → HTTP 201
L246 成立　api.get(path, headers=invoker).status_code == 403
GET /api/invoke/9866475e47a74ecf8101d79005a023b1/sandbox/finance/items → HTTP 403（3回）
POST /api/requests/9866475e47a74ecf8101d79005a023b1/finance/sandbox → HTTP 200（3回）
L251 成立　rejected.status_code == 403
GET /api/audit → HTTP 200（2回）
L256 成立　[(e['action'], e['detail']) for e in denied] == [('invoke.denied', '403')]
L262 成立　api.post(decide, headers=user, json=approval).status_code == 403
POST /api/requests/9866475e47a74ecf8101d79005a023b1/finance/sandbox → HTTP 403
L264 成立　result.status_code == 200
L266 成立　api.get(path.replace('/finance/', '/supply/'), headers=invoker).status_code == 403
GET /api/invoke/9866475e47a74ecf8101d79005a023b1/sandbox/supply/items → HTTP 403
L268 成立　api.get(f'invoke/{key}/{other}/finance/items', headers=invoker).status_code == 403
GET /api/invoke/9866475e47a74ecf8101d79005a023b1/production/finance/items → HTTP 403
GET /api/invoke/9866475e47a74ecf8101d79005a023b1/sandbox/finance/items → HTTP 200
L270 成立　call.status_code == 200
L271 成立　call.json() == {'items': [{'sku': 'TS-01', 'stock': 12}]}
L273 成立　api.get(path + '/TS-01', headers=invoker).raise_for_status().json() == {'sku': 'TS-01', 'stock': 12}（2回）
GET /api/invoke/9866475e47a74ecf8101d79005a023b1/sandbox/finance/items/TS-01 → HTTP 200
GET /api/invoke/9866475e47a74ecf8101d79005a023b1/sandbox/finance/items/UNKNOWN → HTTP 404
L278 成立　missing.status_code == 404
L279 成立　missing.json() == {'message': '商品が見つかりません'}
L285 成立　{e['action'] for e in audit} == {'invoke.start', 'invoke.end'}
L287 成立　(e['actor'], e['asset_id'], e['environment'], e['project']) == ('batch' if identity == 'machine' else user_id, key, environment, 'finance')（4回）
L293 成立　datetime.fromisoformat(e['at'])（2回）
L295 成立　api.post(decide, headers=owner, json=revoke).status_code == 200
L296 成立　api.get(path, headers=invoker).status_code == 403
L300 成立　len(matches) == 1（2回）
L301 成立　(matches[0]['status'], matches[0]['method']) == (response.status_code, 'GET')（2回）
L302 成立　datetime.fromisoformat(matches[0]['at']).tzinfo（2回）
L303 成立　matches[0]['operation'] == ('/items' if response.is_success else None)（2回）
L304 成立　matches[0]['level'] == ('INFO' if response.is_success else 'WARN')（2回）
L305 成立　matches[0]['source'] == 'api'（2回）
L306 成立　set(matches[0]) == {'event', 'at', 'route', 'operation', 'method', 'request_id', 'status', 'source', 'level', 'reason', 'screen', 'actor_id', 'target_subject_id', 'asset_id', 'operator_action'}（2回）
```

### 承認した呼び出しを接続先へ転送し、権限取消後は遮断する（システムがLambdaへ接続する）

`tests/e2e/aws/test_portal.py::test_approved_calls_reach_upstream[machine-lambda]`

結果　成功（2.439 秒）

実行したコマンド

```sh
/home/runner/work/tsugite-api/tsugite-api/.venv/bin/python -m pytest -q tests/e2e/aws --junitxml=artifacts/aws-emulator.xml
```

実行結果

```text
tests/e2e/aws/test_portal.py::test_approved_calls_reach_upstream[machine-lambda]　成功
却下後 GET 403 → invoke.denied（2f4b80e2283948d49eb6f785d93c450c）。再申請・承認後 GET 200 → invoke.start / invoke.end（cf797afcec134bfeb5d01baa9f8d05ef）。両IDをHTTPアクセスログの同一ステータスと照合。
GET /api/me → HTTP 200
L217 成立　result.status_code == 200
L219 成立　result.json()['projects'] == ['finance']
L221 成立　api.get('me', headers=invoker).status_code == 403
GET /api/me → HTTP 403
L222 成立　api.get('me', headers=headers('no_scope')).status_code == 401
GET /api/me → HTTP 401
POST /api/apis → HTTP 201
L234 成立　result.status_code == 201
PUT /api/apis/9231c41d90494e31aa7db1de66fbd9c9/publication → HTTP 200
POST /api/apis/9231c41d90494e31aa7db1de66fbd9c9/publication-decisions → HTTP 200
L238 成立　result.status_code == 200
POST /api/apis/9231c41d90494e31aa7db1de66fbd9c9/requests → HTTP 201（2回）
L241 成立　result.status_code == 201
L246 成立　api.get(path, headers=invoker).status_code == 403
GET /api/invoke/9231c41d90494e31aa7db1de66fbd9c9/sandbox/finance/items → HTTP 403（3回）
POST /api/requests/9231c41d90494e31aa7db1de66fbd9c9/finance/sandbox → HTTP 200（3回）
L251 成立　rejected.status_code == 403
GET /api/audit → HTTP 200（2回）
L256 成立　[(e['action'], e['detail']) for e in denied] == [('invoke.denied', '403')]
L262 成立　api.post(decide, headers=user, json=approval).status_code == 403
POST /api/requests/9231c41d90494e31aa7db1de66fbd9c9/finance/sandbox → HTTP 403
L264 成立　result.status_code == 200
L266 成立　api.get(path.replace('/finance/', '/supply/'), headers=invoker).status_code == 403
GET /api/invoke/9231c41d90494e31aa7db1de66fbd9c9/sandbox/supply/items → HTTP 403
L268 成立　api.get(f'invoke/{key}/{other}/finance/items', headers=invoker).status_code == 403
GET /api/invoke/9231c41d90494e31aa7db1de66fbd9c9/production/finance/items → HTTP 403
GET /api/invoke/9231c41d90494e31aa7db1de66fbd9c9/sandbox/finance/items → HTTP 200
L270 成立　call.status_code == 200
L271 成立　call.json() == {'items': [{'sku': 'TS-01', 'stock': 12}]}
L273 成立　api.get(path + '/TS-01', headers=invoker).raise_for_status().json() == {'sku': 'TS-01', 'stock': 12}（2回）
GET /api/invoke/9231c41d90494e31aa7db1de66fbd9c9/sandbox/finance/items/TS-01 → HTTP 200
GET /api/invoke/9231c41d90494e31aa7db1de66fbd9c9/sandbox/finance/items/UNKNOWN → HTTP 404
L278 成立　missing.status_code == 404
L279 成立　missing.json() == {'message': '商品が見つかりません'}
L285 成立　{e['action'] for e in audit} == {'invoke.start', 'invoke.end'}
L287 成立　(e['actor'], e['asset_id'], e['environment'], e['project']) == ('batch' if identity == 'machine' else user_id, key, environment, 'finance')（4回）
L293 成立　datetime.fromisoformat(e['at'])（2回）
L295 成立　api.post(decide, headers=owner, json=revoke).status_code == 200
L296 成立　api.get(path, headers=invoker).status_code == 403
L300 成立　len(matches) == 1（2回）
L301 成立　(matches[0]['status'], matches[0]['method']) == (response.status_code, 'GET')（2回）
L302 成立　datetime.fromisoformat(matches[0]['at']).tzinfo（2回）
L303 成立　matches[0]['operation'] == ('/items' if response.is_success else None)（2回）
L304 成立　matches[0]['level'] == ('INFO' if response.is_success else 'WARN')（2回）
L305 成立　matches[0]['source'] == 'api'（2回）
L306 成立　set(matches[0]) == {'event', 'at', 'route', 'operation', 'method', 'request_id', 'status', 'source', 'level', 'reason', 'screen', 'actor_id', 'target_subject_id', 'asset_id', 'operator_action'}（2回）
```

### 承認した呼び出しを接続先へ転送し、権限取消後は遮断する（利用者がHTTPS先へ接続する）

`tests/e2e/aws/test_portal.py::test_approved_calls_reach_upstream[cognito-https]`

結果　成功（2.213 秒）

実行したコマンド

```sh
/home/runner/work/tsugite-api/tsugite-api/.venv/bin/python -m pytest -q tests/e2e/aws --junitxml=artifacts/aws-emulator.xml
```

実行結果

```text
tests/e2e/aws/test_portal.py::test_approved_calls_reach_upstream[cognito-https]　成功
却下後 GET 403 → invoke.denied（8ce1e7db67d242d9bba1cc06bb8a2751）。再申請・承認後 GET 200 → invoke.start / invoke.end（7962b8d56c8d4148a77360f59f716f04）。両IDをHTTPアクセスログの同一ステータスと照合。
GET /api/me → HTTP 200
L217 成立　result.status_code == 200
L219 成立　result.json()['projects'] == ['finance']
POST /api/apis → HTTP 201
L234 成立　result.status_code == 201
PUT /api/apis/cabc7f817ce144549a28c99115858d73/publication → HTTP 200
POST /api/apis/cabc7f817ce144549a28c99115858d73/publication-decisions → HTTP 200
L238 成立　result.status_code == 200
POST /api/apis/cabc7f817ce144549a28c99115858d73/requests → HTTP 201（2回）
L241 成立　result.status_code == 201
POST /api/credentials → HTTP 201
L246 成立　api.get(path, headers=invoker).status_code == 403
GET /api/invoke/cabc7f817ce144549a28c99115858d73/sandbox/finance/items → HTTP 403（3回）
POST /api/requests/cabc7f817ce144549a28c99115858d73/finance/sandbox → HTTP 200（3回）
L251 成立　rejected.status_code == 403
GET /api/audit → HTTP 200（2回）
L256 成立　[(e['action'], e['detail']) for e in denied] == [('invoke.denied', '403')]
L258 成立　all((method == 'HEAD' for method, _ in calls))
L262 成立　api.post(decide, headers=user, json=approval).status_code == 403
POST /api/requests/cabc7f817ce144549a28c99115858d73/finance/sandbox → HTTP 403
L264 成立　result.status_code == 200
L266 成立　api.get(path.replace('/finance/', '/supply/'), headers=invoker).status_code == 403
GET /api/invoke/cabc7f817ce144549a28c99115858d73/sandbox/supply/items → HTTP 403
L268 成立　api.get(f'invoke/{key}/{other}/finance/items', headers=invoker).status_code == 403
GET /api/invoke/cabc7f817ce144549a28c99115858d73/production/finance/items → HTTP 403
GET /api/invoke/cabc7f817ce144549a28c99115858d73/sandbox/finance/items → HTTP 200
L270 成立　call.status_code == 200
L271 成立　call.json() == {'items': [{'sku': 'TS-01', 'stock': 12}]}
L285 成立　{e['action'] for e in audit} == {'invoke.start', 'invoke.end'}
L287 成立　(e['actor'], e['asset_id'], e['environment'], e['project']) == ('batch' if identity == 'machine' else user_id, key, environment, 'finance')（4回）
L293 成立　datetime.fromisoformat(e['at'])（2回）
L295 成立　api.post(decide, headers=owner, json=revoke).status_code == 200
L296 成立　api.get(path, headers=invoker).status_code == 403
L300 成立　len(matches) == 1（2回）
L301 成立　(matches[0]['status'], matches[0]['method']) == (response.status_code, 'GET')（2回）
L302 成立　datetime.fromisoformat(matches[0]['at']).tzinfo（2回）
L303 成立　matches[0]['operation'] == ('/items' if response.is_success else None)（2回）
L304 成立　matches[0]['level'] == ('INFO' if response.is_success else 'WARN')（2回）
L305 成立　matches[0]['source'] == 'api'（2回）
L306 成立　set(matches[0]) == {'event', 'at', 'route', 'operation', 'method', 'request_id', 'status', 'source', 'level', 'reason', 'screen', 'actor_id', 'target_subject_id', 'asset_id', 'operator_action'}（2回）
L344 成立　('HEAD', '/warehouse') in calls
L345 成立　[path for method, path in calls if method == 'GET'] == ['/warehouse/v1/items']
```

### 利用権の操作列を再生し、取消や別環境では接続先への転送が起きない。（形式仕様の操作と期待状態を照合する。）

`packages/backend/tests/test_quint_grants.py::test_grant_history[grants.closedTest]`

結果　成功（0.270 秒）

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
PUT /api/apis/0242254fa43b4647a293cb41297ce389/publication → HTTP 200（2回）
POST /api/demo/admin → HTTP 200（2回）
POST /api/apis/0242254fa43b4647a293cb41297ce389/publication-decisions → HTTP 200
PUT /api/apis/967fd21fbee941db8d76426ae77125fe/publication → HTTP 200
POST /api/apis/967fd21fbee941db8d76426ae77125fe/publication-decisions → HTTP 200
POST /api/credentials → HTTP 201
POST /api/apis/0242254fa43b4647a293cb41297ce389/requests → HTTP 201
L55 成立　resp.status_code == step['response']（4回）
L56 成立　upstream.call_count - before == int(step['forwarded'])（4回）
GET /api/requests → HTTP 200（4回）
L59 成立　(row['status'] if row else 'absent') == step['status']（4回）
L62 成立　portal.get(url, headers=owner).raise_for_status().json()['published'] == step['listed']（4回）
GET /api/apis/0242254fa43b4647a293cb41297ce389 → HTTP 200（4回）
POST /api/requests/0242254fa43b4647a293cb41297ce389/finance/sandbox → HTTP 200
POST /api/apis/0242254fa43b4647a293cb41297ce389/requests → HTTP 409
```

### 利用権の操作列を再生し、取消や別環境では接続先への転送が起きない。（形式仕様の操作と期待状態を照合する。）

`packages/backend/tests/test_quint_grants.py::test_grant_history[grants.lifecycleTest]`

結果　成功（0.383 秒）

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
PUT /api/apis/d61b304b2eb546a4a2d9c3facfb2e9b5/publication → HTTP 200（2回）
POST /api/demo/admin → HTTP 200（2回）
POST /api/apis/d61b304b2eb546a4a2d9c3facfb2e9b5/publication-decisions → HTTP 200
PUT /api/apis/5135e429065241baa721b93da3a6126f/publication → HTTP 200
POST /api/apis/5135e429065241baa721b93da3a6126f/publication-decisions → HTTP 200
POST /api/credentials → HTTP 201
POST /api/apis/d61b304b2eb546a4a2d9c3facfb2e9b5/requests → HTTP 201
L55 成立　resp.status_code == step['response']（8回）
L56 成立　upstream.call_count - before == int(step['forwarded'])（8回）
GET /api/requests → HTTP 200（8回）
L59 成立　(row['status'] if row else 'absent') == step['status']（8回）
L62 成立　portal.get(url, headers=owner).raise_for_status().json()['published'] == step['listed']（8回）
GET /api/apis/d61b304b2eb546a4a2d9c3facfb2e9b5 → HTTP 200（8回）
GET /api/invoke/d61b304b2eb546a4a2d9c3facfb2e9b5/sandbox/finance/items → HTTP 403（2回）
POST /api/requests/d61b304b2eb546a4a2d9c3facfb2e9b5/finance/sandbox → HTTP 200（2回）
GET /api/invoke/d61b304b2eb546a4a2d9c3facfb2e9b5/sandbox/finance/items → HTTP 200（2回）
```

### 利用権の操作列を再生し、取消や別環境では接続先への転送が起きない。（形式仕様の操作と期待状態を照合する。）

`packages/backend/tests/test_quint_grants.py::test_grant_history[grants.reapplyTest]`

結果　成功（0.435 秒）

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
PUT /api/apis/f7e82c0e44674a3d950edbd41d8b3e68/publication → HTTP 200
POST /api/demo/admin → HTTP 200（2回）
POST /api/apis/f7e82c0e44674a3d950edbd41d8b3e68/publication-decisions → HTTP 200
PUT /api/apis/c7ea257bcfd140009293959de97ad387/publication → HTTP 200
POST /api/apis/c7ea257bcfd140009293959de97ad387/publication-decisions → HTTP 200
POST /api/credentials → HTTP 201
POST /api/apis/f7e82c0e44674a3d950edbd41d8b3e68/requests → HTTP 201（4回）
L55 成立　resp.status_code == step['response']（10回）
L56 成立　upstream.call_count - before == int(step['forwarded'])（10回）
GET /api/requests → HTTP 200（10回）
L59 成立　(row['status'] if row else 'absent') == step['status']（10回）
L62 成立　portal.get(url, headers=owner).raise_for_status().json()['published'] == step['listed']（10回）
GET /api/apis/f7e82c0e44674a3d950edbd41d8b3e68 → HTTP 200（10回）
POST /api/apis/f7e82c0e44674a3d950edbd41d8b3e68/requests → HTTP 409
POST /api/requests/f7e82c0e44674a3d950edbd41d8b3e68/finance/sandbox → HTTP 200（4回）
POST /api/requests/f7e82c0e44674a3d950edbd41d8b3e68/finance/sandbox → HTTP 409
```

### 利用権の操作列を再生し、取消や別環境では接続先への転送が起きない。（形式仕様の操作と期待状態を照合する。）

`packages/backend/tests/test_quint_grants.py::test_grant_history[grants.scopeTest]`

結果　成功（0.572 秒）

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
PUT /api/apis/4490f4cad9d54b89877c3fb3e51ef718/publication → HTTP 200
POST /api/demo/admin → HTTP 200（2回）
POST /api/apis/4490f4cad9d54b89877c3fb3e51ef718/publication-decisions → HTTP 200
PUT /api/apis/28d4347e08cd4efab8bdf238d6221865/publication → HTTP 200
POST /api/apis/28d4347e08cd4efab8bdf238d6221865/publication-decisions → HTTP 200
POST /api/credentials → HTTP 201
POST /api/apis/4490f4cad9d54b89877c3fb3e51ef718/requests → HTTP 201
L55 成立　resp.status_code == step['response']（6回）
L56 成立　upstream.call_count - before == int(step['forwarded'])（6回）
GET /api/requests → HTTP 200（6回）
L59 成立　(row['status'] if row else 'absent') == step['status']（6回）
L62 成立　portal.get(url, headers=owner).raise_for_status().json()['published'] == step['listed']（6回）
GET /api/apis/4490f4cad9d54b89877c3fb3e51ef718 → HTTP 200（6回）
POST /api/requests/4490f4cad9d54b89877c3fb3e51ef718/finance/sandbox → HTTP 200
GET /api/invoke/4490f4cad9d54b89877c3fb3e51ef718/sandbox/finance/items → HTTP 200
GET /api/invoke/4490f4cad9d54b89877c3fb3e51ef718/production/finance/items → HTTP 403
GET /api/invoke/4490f4cad9d54b89877c3fb3e51ef718/sandbox/supply/items → HTTP 403
GET /api/invoke/28d4347e08cd4efab8bdf238d6221865/sandbox/finance/items → HTTP 403
```

### 限定公開における提供元・所属・直接属性の各条件を照合する。（形式仕様の操作と期待状態を照合する。）

`packages/backend/tests/test_quint_policy.py::test_audience_policy[audience.visibilityTest]`

結果　成功（0.002 秒）

実行したコマンド

```sh
/home/runner/work/tsugite-api/tsugite-api/.venv/bin/python -m pytest -q packages/backend/tests --cov --cov-config=pyproject.toml --junitxml=artifacts/packages-backend-tests.xml --given-md=artifacts/packages-backend-tests.md --given-html=artifacts/packages-backend-tests.html
```

実行結果

```text
packages/backend/tests/test_quint_policy.py::test_audience_policy[audience.visibilityTest]　成功
L40 成立　workspace.allowed_audience(asset, actor) == step['visible']（8回）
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


[テスト実行記録（JUnit XML）](%E5%88%A9%E7%94%A8%E8%80%85%E3%81%AF%E3%80%81%E5%88%A9%E7%94%A8%E6%A8%A9%E3%81%8C%E6%9C%89%E5%8A%B9%E3%81%AA%E3%81%A8%E3%81%8D%E3%80%81API%E3%82%92%E5%91%BC%E3%81%B3%E5%87%BA%E3%81%99%E3%81%93%E3%81%A8%E3%81%8C%E3%81%A7%E3%81%8D%E3%82%8B.xml)
