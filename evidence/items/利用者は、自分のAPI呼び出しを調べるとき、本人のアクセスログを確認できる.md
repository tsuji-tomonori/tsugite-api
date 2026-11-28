# 利用者は、自分のAPI呼び出しを調べるとき、本人のアクセスログを確認できる

判定　合格

対象コミット　`c66f33f9ed94a9463169010544b08d5df02a32fb`

[検証した要件と変更履歴](https://github.com/tsuji-tomonori/tsugite-api/blob/c66f33f9ed94a9463169010544b08d5df02a32fb/docs/requirements/items/%E5%88%A9%E7%94%A8%E8%80%85%E3%81%AF%E3%80%81%E8%87%AA%E5%88%86%E3%81%AEAPI%E5%91%BC%E3%81%B3%E5%87%BA%E3%81%97%E3%82%92%E8%AA%BF%E3%81%B9%E3%82%8B%E3%81%A8%E3%81%8D%E3%80%81%E6%9C%AC%E4%BA%BA%E3%81%AE%E3%82%A2%E3%82%AF%E3%82%BB%E3%82%B9%E3%83%AD%E3%82%B0%E3%82%92%E7%A2%BA%E8%AA%8D%E3%81%A7%E3%81%8D%E3%82%8B.md)

## 実行したテストと証跡

### 同じ所属でも本人の履歴を分離し、配下の監査・絞り込み・出力と権限解除を検証する。

`packages/backend/tests/test_org_access.py::test_access_log_scopes`

結果　成功（0.906 秒）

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

### 利用者が2ページ目の1件を開き、同じリクエストIDで質問と問い合わせを送れる。

`tests/e2e/browser/test_requirement_flows.py::test_access_log_detail_and_support`

結果　成功（10.336 秒）

検索条件を閉じたスマートフォンのアクセスログ一覧

![検索条件を閉じたスマートフォンのアクセスログ一覧](../screenshots/test_access_log_detail_and_support/log-list.png)

### 監査の役割と呼出時の帰属に従い、本人画面と監査画面の詳細を照合する。（形式仕様の操作と期待状態を照合する。）

`packages/backend/tests/test_quint_governance.py::test_log_history[audit.auditLogTest]`

結果　成功（0.346 秒）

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

結果　成功（0.321 秒）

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


[テスト実行記録（JUnit XML）](%E5%88%A9%E7%94%A8%E8%80%85%E3%81%AF%E3%80%81%E8%87%AA%E5%88%86%E3%81%AEAPI%E5%91%BC%E3%81%B3%E5%87%BA%E3%81%97%E3%82%92%E8%AA%BF%E3%81%B9%E3%82%8B%E3%81%A8%E3%81%8D%E3%80%81%E6%9C%AC%E4%BA%BA%E3%81%AE%E3%82%A2%E3%82%AF%E3%82%BB%E3%82%B9%E3%83%AD%E3%82%B0%E3%82%92%E7%A2%BA%E8%AA%8D%E3%81%A7%E3%81%8D%E3%82%8B.xml)
