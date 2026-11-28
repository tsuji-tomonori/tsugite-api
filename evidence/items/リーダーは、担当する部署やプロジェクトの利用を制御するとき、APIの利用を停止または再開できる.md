# リーダーは、担当する部署やプロジェクトの利用を制御するとき、APIの利用を停止または再開できる

判定　合格

対象コミット　`86aa7c5c300b29fc17750d2fe1b6a5484e6a6c82`

[検証した要件と変更履歴](https://github.com/tsuji-tomonori/tsugite-api/blob/86aa7c5c300b29fc17750d2fe1b6a5484e6a6c82/docs/requirements/items/%E3%83%AA%E3%83%BC%E3%83%80%E3%83%BC%E3%81%AF%E3%80%81%E6%8B%85%E5%BD%93%E3%81%99%E3%82%8B%E9%83%A8%E7%BD%B2%E3%82%84%E3%83%97%E3%83%AD%E3%82%B8%E3%82%A7%E3%82%AF%E3%83%88%E3%81%AE%E5%88%A9%E7%94%A8%E3%82%92%E5%88%B6%E5%BE%A1%E3%81%99%E3%82%8B%E3%81%A8%E3%81%8D%E3%80%81API%E3%81%AE%E5%88%A9%E7%94%A8%E3%82%92%E5%81%9C%E6%AD%A2%E3%81%BE%E3%81%9F%E3%81%AF%E5%86%8D%E9%96%8B%E3%81%A7%E3%81%8D%E3%82%8B.md)

## 実行したテストと証跡

### 管理者が組織階層と兼務を設定し、リーダーがキー・利用状況・停止と再開を操作する

`tests/e2e/browser/test_workspace_console.py::test_workspace_key_console`

結果　成功（14.784 秒）

上位部署の利用停止が配下の経理部に反映された状態

![上位部署の利用停止が配下の経理部に反映された状態](../screenshots/workspace/stopped.png)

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

### 担当リーダーが部署を停止すると配下の呼び出しも止まり、再開後は同じ認証情報で利用を続けられる。

`packages/backend/tests/test_required_usage_settings.py::test_project_pause_and_resume_preserves_active_key`

結果　成功（0.266 秒）

実行したコマンド

```sh
/home/runner/work/tsugite-api/tsugite-api/.venv/bin/python -m pytest -q packages/backend/tests --cov --cov-config=pyproject.toml --junitxml=artifacts/packages-backend-tests.xml --given-md=artifacts/packages-backend-tests.md --given-html=artifacts/packages-backend-tests.html
```

実行結果

```text
packages/backend/tests/test_required_usage_settings.py::test_project_pause_and_resume_preserves_active_key　成功
POST /api/demo/admin → HTTP 200（2回）
POST /api/demo/provider → HTTP 200
POST /api/demo/consumer → HTTP 200
POST /api/apis → HTTP 201
PUT /api/apis/3584f233a6484581bdc9c6ec6cf90906/publication → HTTP 200
POST /api/apis/3584f233a6484581bdc9c6ec6cf90906/publication-decisions → HTTP 200
POST /api/apis/3584f233a6484581bdc9c6ec6cf90906/requests → HTTP 201
POST /api/requests/3584f233a6484581bdc9c6ec6cf90906/finance/sandbox → HTTP 200
L171 成立　portal.put('/api/workspace/units/operations', headers=admin, json={'name': '業務部', 'kind': 'department'}).status_code == 200（7回）
PUT /api/workspace/units/operations → HTTP 200
L179 成立　portal.put('/api/workspace/units/finance', headers=admin, json={'name': '経理', 'kind': 'project', 'parent': 'operations'}).status_code == 200（7回）
PUT /api/workspace/units/finance → HTTP 200
GET /api/me → HTTP 200
L188 成立　portal.put('/api/workspace/memberships', headers=admin, json={'subject': subject, 'unit_id': 'operations', 'leader': True}).status_code == 200（7回）
PUT /api/workspace/memberships → HTTP 200
POST /api/credentials → HTTP 201
L207 成立　issued.status_code == 201
L209 成立　portal.get(invoke_url, headers=caller).status_code == 200
GET /api/invoke/stock-lookup/sandbox/finance/items → HTTP 200（2回）
PUT /api/workspace/units/operations/state → HTTP 200（2回）
L214 成立　state.status_code == 200 and state.json()['stopped'] is stopped（2回）
L215 成立　portal.get(invoke_url, headers=caller).status_code == expected（2回）
GET /api/invoke/stock-lookup/sandbox/finance/items → HTTP 403
```


[テスト実行記録（JUnit XML）](%E3%83%AA%E3%83%BC%E3%83%80%E3%83%BC%E3%81%AF%E3%80%81%E6%8B%85%E5%BD%93%E3%81%99%E3%82%8B%E9%83%A8%E7%BD%B2%E3%82%84%E3%83%97%E3%83%AD%E3%82%B8%E3%82%A7%E3%82%AF%E3%83%88%E3%81%AE%E5%88%A9%E7%94%A8%E3%82%92%E5%88%B6%E5%BE%A1%E3%81%99%E3%82%8B%E3%81%A8%E3%81%8D%E3%80%81API%E3%81%AE%E5%88%A9%E7%94%A8%E3%82%92%E5%81%9C%E6%AD%A2%E3%81%BE%E3%81%9F%E3%81%AF%E5%86%8D%E9%96%8B%E3%81%A7%E3%81%8D%E3%82%8B.xml)
