# 管理者は、APIへの不正アクセスを検知したとき、対象のAPIへのアクセスを一時停止できる

判定　合格

対象コミット　`c66f33f9ed94a9463169010544b08d5df02a32fb`

[検証した要件と変更履歴](https://github.com/tsuji-tomonori/tsugite-api/blob/c66f33f9ed94a9463169010544b08d5df02a32fb/docs/requirements/items/%E7%AE%A1%E7%90%86%E8%80%85%E3%81%AF%E3%80%81API%E3%81%B8%E3%81%AE%E4%B8%8D%E6%AD%A3%E3%82%A2%E3%82%AF%E3%82%BB%E3%82%B9%E3%82%92%E6%A4%9C%E7%9F%A5%E3%81%97%E3%81%9F%E3%81%A8%E3%81%8D%E3%80%81%E5%AF%BE%E8%B1%A1%E3%81%AEAPI%E3%81%B8%E3%81%AE%E3%82%A2%E3%82%AF%E3%82%BB%E3%82%B9%E3%82%92%E4%B8%80%E6%99%82%E5%81%9C%E6%AD%A2%E3%81%A7%E3%81%8D%E3%82%8B.md)

## 実行したテストと証跡

### 拒否を記録した対象APIを管理者が一時停止し、許可済みの呼び出しだけを対象別に止められる。

`tests/e2e/browser/test_requirement_flows.py::test_admin_stops_target_after_denial`

結果　成功（7.049 秒）

拒否を検知した対象APIの一時停止

![拒否を検知した対象APIの一時停止](../screenshots/test_admin_stops_target_after_denial/suspended.png)

### 承認した環境だけで呼び出せ、取消後の拒否を監査できる

`packages/backend/tests/test_catalog.py::test_lifecycle`

結果　成功（0.781 秒）

実行したコマンド

```sh
/home/runner/work/tsugite-api/tsugite-api/.venv/bin/python -m pytest -q packages/backend/tests --cov --cov-config=pyproject.toml --junitxml=artifacts/packages-backend-tests.xml --given-md=artifacts/packages-backend-tests.md --given-html=artifacts/packages-backend-tests.html
```

実行結果

```text
packages/backend/tests/test_catalog.py::test_lifecycle　成功
POST /api/demo/provider → HTTP 200
POST /api/demo/consumer → HTTP 200
POST /api/demo/auditor → HTTP 200
L81 成立　api.get('/api/apis').status_code == 401
GET /api/apis → HTTP 401
L82 成立　api.post('/api/apis', headers=u, json=FORM).status_code == 403
POST /api/apis → HTTP 403
POST /api/apis → HTTP 201
L84 成立　created.status_code == 201
L88 成立　api.get(url, headers=u).status_code == 404
GET /api/apis/cf0b9574082e4f7dab1ed19b281394fd → HTTP 404（2回）
L89 成立　api.get('/api/apis?inventory=true', headers=p).json()[0]['id'] == key
GET /api/apis → HTTP 200（3回）
L91 成立　api.put(url + '/publication?published=true', headers=u).status_code == 403
PUT /api/apis/cf0b9574082e4f7dab1ed19b281394fd/publication → HTTP 403
L92 成立　publish_asset(api, url, p).status_code == 200
PUT /api/apis/cf0b9574082e4f7dab1ed19b281394fd/publication → HTTP 200（2回）
POST /api/demo/admin → HTTP 200
POST /api/apis/cf0b9574082e4f7dab1ed19b281394fd/publication-decisions → HTTP 200
L93 成立　len(api.get('/api/apis?q=棚卸', headers=u).json()) == 1
L95 成立　api.post(url + '/requests', headers=u, json={**apply, 'project': 'supply'}).status_code == 403（8回）
POST /api/apis/cf0b9574082e4f7dab1ed19b281394fd/requests → HTTP 403
POST /api/apis/cf0b9574082e4f7dab1ed19b281394fd/requests → HTTP 201
L100 成立　res.status_code == 201
L101 成立　api.post(url + '/requests', headers=u, json=apply).status_code == 409
POST /api/apis/cf0b9574082e4f7dab1ed19b281394fd/requests → HTTP 409（2回）
POST /api/credentials → HTTP 201
L105 成立　api.get(path, headers=call).status_code == 403
GET /api/invoke/cf0b9574082e4f7dab1ed19b281394fd/sandbox/finance/items → HTTP 403（3回）
L106 成立　api.post(endpoint, headers=u, json=approval).status_code == 403
POST /api/requests/cf0b9574082e4f7dab1ed19b281394fd/finance/sandbox → HTTP 403
POST /api/requests/cf0b9574082e4f7dab1ed19b281394fd/finance/sandbox → HTTP 200（2回）
L108 成立　active.status_code == 200
L110 成立　api.post(endpoint, headers=p, json=approval).status_code == 409
POST /api/requests/cf0b9574082e4f7dab1ed19b281394fd/finance/sandbox → HTTP 409
L111 成立　api.get(path, headers=u).status_code == 403
L112 成立　api.get(path, headers=call).json()['project'] == 'finance'
GET /api/invoke/cf0b9574082e4f7dab1ed19b281394fd/sandbox/finance/items → HTTP 200（2回）
L113 成立　api.get(path.replace('sandbox', 'production'), headers=call).status_code == 403
GET /api/invoke/cf0b9574082e4f7dab1ed19b281394fd/production/finance/items → HTTP 403
L114 成立　api.post(path, headers=call).status_code == 404
POST /api/invoke/cf0b9574082e4f7dab1ed19b281394fd/sandbox/finance/items → HTTP 404
L115 成立　api.get(path + '/unknown', headers=call).status_code == 404
GET /api/invoke/cf0b9574082e4f7dab1ed19b281394fd/sandbox/finance/items/unknown → HTTP 404
L116 成立　api.put(url + '/publication?published=false', headers=p).status_code == 200
L117 成立　api.get('/api/apis', headers=u).json() == []
L118 成立　api.get(url, headers=u).status_code == 200
GET /api/apis/cf0b9574082e4f7dab1ed19b281394fd → HTTP 200
L119 成立　api.get(path, headers=call).status_code == 200
L120 成立　api.post(url + '/requests', headers=u, json={**apply, 'environment': 'production'}).status_code == 409（8回）
L128 成立　api.post(endpoint, headers=p, json=revoke).status_code == 200
L131 成立　denied.status_code == 403
L132 成立　api.get(url, headers=u).status_code == 404
GET /api/audit → HTTP 200（2回）
L134 成立　{'register', 'publish', 'unpublish', 'apply', 'approve', 'revoke', 'invoke.start', 'invoke.end', 'invoke.denied'} <= {e['action'] for e in events}（3回）
L148 成立　len(filtered) == 1 and filtered[0]['actor'] == 'consumer'
L149 成立　api.get('/api/requests?incoming=true', headers=u).json() == []
GET /api/requests → HTTP 200（2回）
L150 成立　api.get('/api/requests', headers=audit).json() == []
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


[テスト実行記録（JUnit XML）](%E7%AE%A1%E7%90%86%E8%80%85%E3%81%AF%E3%80%81API%E3%81%B8%E3%81%AE%E4%B8%8D%E6%AD%A3%E3%82%A2%E3%82%AF%E3%82%BB%E3%82%B9%E3%82%92%E6%A4%9C%E7%9F%A5%E3%81%97%E3%81%9F%E3%81%A8%E3%81%8D%E3%80%81%E5%AF%BE%E8%B1%A1%E3%81%AEAPI%E3%81%B8%E3%81%AE%E3%82%A2%E3%82%AF%E3%82%BB%E3%82%B9%E3%82%92%E4%B8%80%E6%99%82%E5%81%9C%E6%AD%A2%E3%81%A7%E3%81%8D%E3%82%8B.xml)
