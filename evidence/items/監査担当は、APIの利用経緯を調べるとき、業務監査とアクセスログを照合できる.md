# 監査担当は、APIの利用経緯を調べるとき、業務監査とアクセスログを照合できる

判定　合格

対象コミット　`86aa7c5c300b29fc17750d2fe1b6a5484e6a6c82`

[検証した要件と変更履歴](https://github.com/tsuji-tomonori/tsugite-api/blob/86aa7c5c300b29fc17750d2fe1b6a5484e6a6c82/docs/requirements/items/%E7%9B%A3%E6%9F%BB%E6%8B%85%E5%BD%93%E3%81%AF%E3%80%81API%E3%81%AE%E5%88%A9%E7%94%A8%E7%B5%8C%E7%B7%AF%E3%82%92%E8%AA%BF%E3%81%B9%E3%82%8B%E3%81%A8%E3%81%8D%E3%80%81%E6%A5%AD%E5%8B%99%E7%9B%A3%E6%9F%BB%E3%81%A8%E3%82%A2%E3%82%AF%E3%82%BB%E3%82%B9%E3%83%AD%E3%82%B0%E3%82%92%E7%85%A7%E5%90%88%E3%81%A7%E3%81%8D%E3%82%8B.md)

## 実行したテストと証跡

### 監査担当が他の利用者のアクセスと業務監査を同じIDで照合し、両方の記録を保存できる。

`tests/e2e/browser/test_requirement_flows.py::test_auditor_cross_checks_exports`

結果　成功（6.090 秒）

同じ実行の開始と終了を照合した監査担当の画面

![同じ実行の開始と終了を照合した監査担当の画面](../screenshots/test_auditor_cross_checks_exports/trace-audit.png)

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

### 同じ所属でも本人の履歴を分離し、配下の監査・絞り込み・出力と権限解除を検証する。

`packages/backend/tests/test_org_access.py::test_access_log_scopes`

結果　成功（0.874 秒）

実行したコマンド

```sh
/home/runner/work/tsugite-api/tsugite-api/.venv/bin/python -m pytest -q packages/backend/tests --cov --cov-config=pyproject.toml --junitxml=artifacts/packages-backend-tests.xml --given-md=artifacts/packages-backend-tests.md --given-html=artifacts/packages-backend-tests.html
```

実行結果

```text
packages/backend/tests/test_org_access.py::test_access_log_scopes　成功
POST /api/demo/admin → HTTP 200
PUT /api/workspace/units/corp → HTTP 200
PUT /api/workspace/units/east → HTTP 200
PUT /api/workspace/units/desk → HTTP 200
PUT /api/workspace/units/west → HTTP 200
PUT /api/workspace/units/field → HTTP 200
PUT /api/workspace/memberships → HTTP 200（7回）
POST /api/demo/applicant → HTTP 200
POST /api/demo/approver → HTTP 200
POST /api/demo/neighbor → HTTP 200
POST /api/demo/title-user → HTTP 200
L292 成立　ids(lead) == {'own'}
GET /api/access-logs → HTTP 200（10回）
GET /api/access-logs/download → HTTP 200（10回）
L293 成立　ids(admin) == set()
L294 成立　ids(member) == {'peer', 'outside', 'child'}
L295 成立　ids(lead, scope='audit') == {'own', 'peer', 'child'}
L296 成立　ids(lead, scope='audit', unit='desk') == {'child'}
L297 成立　ids(lead, scope='audit', unit='field') == {'peer', 'own'}
L298 成立　ids(admin, scope='audit') == {'own', 'peer', 'child', 'outside'}
L299 成立　ids(admin, scope='audit', unit='west') == {'outside'}
L307 成立　api.get(url, headers=identity, params={**params, 'request_id': 'peer'}).status_code == 403（72回）
GET /api/access-logs → HTTP 403（3回）
GET /api/access-logs/detail → HTTP 403（4回）
GET /api/access-logs/download → HTTP 403（3回）
GET /api/access-logs/dimensions → HTTP 403（3回）
L317 成立　api.get('/api/access-logs/detail', headers=identity, params={'scope': scope, 'request_id': trace}).status_code == status（24回）
GET /api/access-logs/detail → HTTP 404（3回）
GET /api/access-logs/detail → HTTP 200
GET /api/audit → HTTP 200
L323 成立　{r['request_id'] for r in api.get('/api/audit', headers=lead).json() if r['action'] == 'invoke.end'} == {'child', 'own', 'peer'}（4回）
DELETE /api/workspace/memberships → HTTP 200（2回）
L333 成立　ids(lead, scope='audit') == {'own', 'peer'}
L334 成立　api.get('/api/access-logs/detail', headers=lead, params={'scope': 'audit', 'request_id': 'peer'}).status_code == 403（7回）
L340 成立　ids(lead) == {'own'}
```

### 監査の役割と呼出時の帰属に従い、本人画面と監査画面の詳細を照合する。（形式仕様の操作と期待状態を照合する。）

`packages/backend/tests/test_quint_governance.py::test_log_history[audit.auditLogTest]`

結果　成功（0.505 秒）

実行したコマンド

```sh
/home/runner/work/tsugite-api/tsugite-api/.venv/bin/python -m pytest -q packages/backend/tests --cov --cov-config=pyproject.toml --junitxml=artifacts/packages-backend-tests.xml --given-md=artifacts/packages-backend-tests.md --given-html=artifacts/packages-backend-tests.html
```

実行結果

```text
packages/backend/tests/test_quint_governance.py::test_log_history[audit.auditLogTest]　成功
POST /api/demo/admin → HTTP 200
PUT /api/workspace/units/corp → HTTP 200
PUT /api/workspace/units/east → HTTP 200
PUT /api/workspace/units/desk → HTTP 200
PUT /api/workspace/units/west → HTTP 200
PUT /api/workspace/units/field → HTTP 200
PUT /api/workspace/memberships → HTTP 200（7回）
POST /api/demo/applicant → HTTP 200
POST /api/demo/approver → HTTP 200
POST /api/demo/neighbor → HTTP 200
POST /api/demo/title-user → HTTP 200
POST /api/demo/auditor → HTTP 200
GET /api/access-logs/detail → HTTP 200（4回）
L142 成立　resp.status_code == step['response']（6回）
L144 成立　resp.json()['request_id'] == trace（4回）
GET /api/access-logs/detail → HTTP 404
GET /api/access-logs/detail → HTTP 403
```

### 監査の役割と呼出時の帰属に従い、本人画面と監査画面の詳細を照合する。（形式仕様の操作と期待状態を照合する。）

`packages/backend/tests/test_quint_governance.py::test_log_history[audit.personalLogTest]`

結果　成功（0.602 秒）

実行したコマンド

```sh
/home/runner/work/tsugite-api/tsugite-api/.venv/bin/python -m pytest -q packages/backend/tests --cov --cov-config=pyproject.toml --junitxml=artifacts/packages-backend-tests.xml --given-md=artifacts/packages-backend-tests.md --given-html=artifacts/packages-backend-tests.html
```

実行結果

```text
packages/backend/tests/test_quint_governance.py::test_log_history[audit.personalLogTest]　成功
POST /api/demo/admin → HTTP 200
PUT /api/workspace/units/corp → HTTP 200
PUT /api/workspace/units/east → HTTP 200
PUT /api/workspace/units/desk → HTTP 200
PUT /api/workspace/units/west → HTTP 200
PUT /api/workspace/units/field → HTTP 200
PUT /api/workspace/memberships → HTTP 200（7回）
POST /api/demo/applicant → HTTP 200
POST /api/demo/approver → HTTP 200
POST /api/demo/neighbor → HTTP 200
POST /api/demo/title-user → HTTP 200
POST /api/demo/auditor → HTTP 200
GET /api/access-logs/detail → HTTP 200
L142 成立　resp.status_code == step['response']（4回）
L144 成立　resp.json()['request_id'] == trace
GET /api/access-logs/detail → HTTP 404（3回）
```


[テスト実行記録（JUnit XML）](%E7%9B%A3%E6%9F%BB%E6%8B%85%E5%BD%93%E3%81%AF%E3%80%81API%E3%81%AE%E5%88%A9%E7%94%A8%E7%B5%8C%E7%B7%AF%E3%82%92%E8%AA%BF%E3%81%B9%E3%82%8B%E3%81%A8%E3%81%8D%E3%80%81%E6%A5%AD%E5%8B%99%E7%9B%A3%E6%9F%BB%E3%81%A8%E3%82%A2%E3%82%AF%E3%82%BB%E3%82%B9%E3%83%AD%E3%82%B0%E3%82%92%E7%85%A7%E5%90%88%E3%81%A7%E3%81%8D%E3%82%8B.xml)
