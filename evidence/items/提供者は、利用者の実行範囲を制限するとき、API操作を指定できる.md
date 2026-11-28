# 提供者は、利用者の実行範囲を制限するとき、API操作を指定できる

判定　合格

対象コミット　`ed2219cd4de1a18762055e8a3db74b8061b6ec7d`

[検証した要件と変更履歴](https://github.com/tsuji-tomonori/tsugite-api/blob/ed2219cd4de1a18762055e8a3db74b8061b6ec7d/docs/requirements/items/%E6%8F%90%E4%BE%9B%E8%80%85%E3%81%AF%E3%80%81%E5%88%A9%E7%94%A8%E8%80%85%E3%81%AE%E5%AE%9F%E8%A1%8C%E7%AF%84%E5%9B%B2%E3%82%92%E5%88%B6%E9%99%90%E3%81%99%E3%82%8B%E3%81%A8%E3%81%8D%E3%80%81API%E6%93%8D%E4%BD%9C%E3%82%92%E6%8C%87%E5%AE%9A%E3%81%A7%E3%81%8D%E3%82%8B.md)

## 実行したテストと証跡

### 提供者が利用者の操作を選び、送料1,400円のHTTPS応答と権限変更直後の転送停止を照合する

`tests/e2e/browser/test_operation_console.py::test_person_operation_console`

結果　成功（14.458 秒）

提供者が利用者の見積参照・計算を許可し、削除を除外した操作権限

![提供者が利用者の見積参照・計算を許可し、削除を除外した操作権限](../screenshots/operation-permissions/selected.png)

```text
利用者に参照・計算、アプリに計算・削除を許可し、両方の範囲内である計算だけをAPI Docsに表示。新しいBearerで4個分1,400円を取得。提供者が全操作を外した後は発行済みトークンを403で拒否し、追加のHTTPS転送は0件。
```

### 提供者は購読者に仕様内の操作を設定でき、解除すると個別設定が一覧から消える。

`packages/backend/tests/test_operation_policy.py::test_subscriber_operation_policy_is_scoped_and_resettable`

結果　成功（0.322 秒）

実行したコマンド

```sh
/home/runner/work/tsugite-api/tsugite-api/.venv/bin/python -m pytest -q packages/backend/tests --cov --cov-config=pyproject.toml --junitxml=artifacts/packages-backend-tests.xml --given-md=artifacts/packages-backend-tests.md --given-html=artifacts/packages-backend-tests.html
```

実行結果

```text
packages/backend/tests/test_operation_policy.py::test_subscriber_operation_policy_is_scoped_and_resettable　成功
POST /api/demo/provider → HTTP 200
POST /api/demo/consumer → HTTP 200
POST /api/apis → HTTP 201
PUT /api/apis/f937fc50e2b4479593c53a7a92761876/publication → HTTP 200
POST /api/demo/admin → HTTP 200
POST /api/apis/f937fc50e2b4479593c53a7a92761876/publication-decisions → HTTP 200
POST /api/apis/f937fc50e2b4479593c53a7a92761876/requests → HTTP 201
POST /api/requests/f937fc50e2b4479593c53a7a92761876/finance/sandbox → HTTP 200
GET /api/apis/f937fc50e2b4479593c53a7a92761876/operation-policy → HTTP 200（4回）
L12 成立　policy['operations'] == ['GET /items'] and policy['permissions'] == {}
GET /api/me → HTTP 200
L14 成立　subject in {entry['subject'] for entry in policy['members']}
L15 成立　portal.get(url, headers=user).status_code == 403
GET /api/apis/f937fc50e2b4479593c53a7a92761876/operation-policy → HTTP 403
L20 成立　save(subject, ['DELETE /undefined']).status_code == 422
PUT /api/apis/f937fc50e2b4479593c53a7a92761876/operation-policy → HTTP 422（2回）
L21 成立　save('missing', []).status_code == 422
L23 成立　save(subject, ops).raise_for_status().json() == {'subject': subject, 'operations': ops}（3回）
PUT /api/apis/f937fc50e2b4479593c53a7a92761876/operation-policy → HTTP 200（3回）
L25 成立　saved == ({} if ops is None else {subject: ops})（3回）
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


[テスト実行記録（JUnit XML）](%E6%8F%90%E4%BE%9B%E8%80%85%E3%81%AF%E3%80%81%E5%88%A9%E7%94%A8%E8%80%85%E3%81%AE%E5%AE%9F%E8%A1%8C%E7%AF%84%E5%9B%B2%E3%82%92%E5%88%B6%E9%99%90%E3%81%99%E3%82%8B%E3%81%A8%E3%81%8D%E3%80%81API%E6%93%8D%E4%BD%9C%E3%82%92%E6%8C%87%E5%AE%9A%E3%81%A7%E3%81%8D%E3%82%8B.xml)
