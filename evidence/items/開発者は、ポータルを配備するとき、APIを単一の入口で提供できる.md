# 開発者は、ポータルを配備するとき、APIを単一の入口で提供できる

判定　合格

対象コミット　`86aa7c5c300b29fc17750d2fe1b6a5484e6a6c82`

[検証した要件と変更履歴](https://github.com/tsuji-tomonori/tsugite-api/blob/86aa7c5c300b29fc17750d2fe1b6a5484e6a6c82/docs/requirements/items/%E9%96%8B%E7%99%BA%E8%80%85%E3%81%AF%E3%80%81%E3%83%9D%E3%83%BC%E3%82%BF%E3%83%AB%E3%82%92%E9%85%8D%E5%82%99%E3%81%99%E3%82%8B%E3%81%A8%E3%81%8D%E3%80%81API%E3%82%92%E5%8D%98%E4%B8%80%E3%81%AE%E5%85%A5%E5%8F%A3%E3%81%A7%E6%8F%90%E4%BE%9B%E3%81%A7%E3%81%8D%E3%82%8B.md)

## 実行したテストと証跡

### 非公開S3、呼び出しの認可、キャッシュと配信の設定が設計どおりである

`packages/infra/tests/test_stack.py::test_access_boundaries`

結果　成功（0.251 秒）

実行したコマンド

```sh
/home/runner/work/tsugite-api/tsugite-api/.venv/bin/python -m pytest -q packages/infra/tests --cov --cov-config=pyproject.toml --junitxml=artifacts/packages-infra-tests.xml --given-md=artifacts/packages-infra-tests.md --given-html=artifacts/packages-infra-tests.html
```

実行結果

```text
packages/infra/tests/test_stack.py::test_access_boundaries　成功
AWS::EC2::NatGateway　期待 0 件 / 実測 0 件
L41 成立　schema in runtime['DependsOn']（2回）
L84 成立　origin['CustomOriginConfig']['OriginProtocolPolicy'] == 'https-only'
L89 成立　secret_id in template.find_resources('AWS::SecretsManager::Secret')
L90 成立　header['HeaderValue'] == {'Fn::Join': ['', ['{{resolve:secretsmanager:', {'Ref': secret_id}, ':SecretString:::}}']]}（2回）
L97 成立　function['Properties']['Environment']['Variables']['ORIGIN_SECRET'] == header['HeaderValue']（6回）
```

### 常時稼働の構成を置かず、Lambdaのメモリ・タイムアウトとログ保存期間を制限する。

`packages/infra/tests/test_cost.py::test_cost_drivers_are_bounded`

結果　成功（0.287 秒）

実行したコマンド

```sh
/home/runner/work/tsugite-api/tsugite-api/.venv/bin/python -m pytest -q packages/infra/tests --cov --cov-config=pyproject.toml --junitxml=artifacts/packages-infra-tests.xml --given-md=artifacts/packages-infra-tests.md --given-html=artifacts/packages-infra-tests.html
```

実行結果

```text
packages/infra/tests/test_cost.py::test_cost_drivers_are_bounded　成功
L32 成立　retention == {30: 7, 90: 1}
```

### 署名が有効な同じ利用者トークンで、正規入口の本人照会は成功し、直接の本人照会は403になる。（入口ヘッダーがない場合は403）

`packages/backend/tests/test_auth.py::test_portal_origin_with_valid_access_token[missing]`

結果　成功（0.896 秒）

実行したコマンド

```sh
/home/runner/work/tsugite-api/tsugite-api/.venv/bin/python -m pytest -q packages/backend/tests --cov --cov-config=pyproject.toml --junitxml=artifacts/packages-backend-tests.xml --given-md=artifacts/packages-backend-tests.md --given-html=artifacts/packages-backend-tests.html
```

実行結果

```text
packages/backend/tests/test_auth.py::test_portal_origin_with_valid_access_token[missing]　成功
GET /api/me → HTTP 200
L107 成立　allowed.status_code == 200 and allowed.json()['subject'] == 'user-id'
GET /api/me → HTTP 403
L109 成立　denied.status_code == 403 and denied.json() == {'detail': '入口を確認してください'}
```

### 署名が有効な同じ利用者トークンで、正規入口の本人照会は成功し、直接の本人照会は403になる。（入口ヘッダーが一致しない場合は403）

`packages/backend/tests/test_auth.py::test_portal_origin_with_valid_access_token[incorrect]`

結果　成功（0.180 秒）

実行したコマンド

```sh
/home/runner/work/tsugite-api/tsugite-api/.venv/bin/python -m pytest -q packages/backend/tests --cov --cov-config=pyproject.toml --junitxml=artifacts/packages-backend-tests.xml --given-md=artifacts/packages-backend-tests.md --given-html=artifacts/packages-backend-tests.html
```

実行結果

```text
packages/backend/tests/test_auth.py::test_portal_origin_with_valid_access_token[incorrect]　成功
GET /api/me → HTTP 200
L107 成立　allowed.status_code == 200 and allowed.json()['subject'] == 'user-id'
GET /api/me → HTTP 403
L109 成立　denied.status_code == 403 and denied.json() == {'detail': '入口を確認してください'}
```

### 権限を毎回照合し、取消後は同じトークンでも拒否する

`packages/backend/tests/test_gateway_event.py::test_gateway_authorizer_rechecks_each_invocation`

結果　成功（0.676 秒）

実行したコマンド

```sh
/home/runner/work/tsugite-api/tsugite-api/.venv/bin/python -m pytest -q packages/backend/tests --cov --cov-config=pyproject.toml --junitxml=artifacts/packages-backend-tests.xml --given-md=artifacts/packages-backend-tests.md --given-html=artifacts/packages-backend-tests.html
```

実行結果

```text
packages/backend/tests/test_gateway_event.py::test_gateway_authorizer_rechecks_each_invocation　成功
POST /api/demo/provider → HTTP 200
POST /api/demo/consumer → HTTP 200
POST /api/apis → HTTP 201
PUT /api/apis/fad3047efa884cbfb8bfc467ca03962f/publication → HTTP 200
POST /api/demo/admin → HTTP 200
POST /api/apis/fad3047efa884cbfb8bfc467ca03962f/publication-decisions → HTTP 200
POST /api/apis/fad3047efa884cbfb8bfc467ca03962f/requests → HTTP 201
POST /api/credentials → HTTP 201
L27 成立　handler({**incoming, 'headers': {'authorization': user['Authorization']}}, None) == {'isAuthorized': False}（2回）
L30 成立　handler(incoming, None) == {'isAuthorized': False}
POST /api/requests/fad3047efa884cbfb8bfc467ca03962f/finance/sandbox → HTTP 200（2回）
L37 成立　handler(incoming, None) == {'isAuthorized': True, 'context': {'subject': 'consumer', 'project': 'finance'}}（2回）
L43 成立　handler(direct, None) == {'isAuthorized': False}（2回）
L44 成立　handler({**incoming, 'requestContext': {'requestId': 'wrong-env'}, 'rawPath': incoming['rawPath'].replace('sandbox', 'production')}, None) == {'isAuthorized': False}（5回）
L52 成立　portal.post(endpoint, headers=owner, json={'revision': approved['revision'], 'reason': '終了', 'action': 'revoke'}).status_code == 200（6回）
L60 成立　handler({**incoming, 'requestContext': {'requestId': 'after-revoke'}}, None) == {'isAuthorized': False}（2回）
GET /api/audit → HTTP 200
L64 成立　len(logs) == 3 and all((e['action'] == 'invoke.denied' for e in logs))
```


[テスト実行記録（JUnit XML）](%E9%96%8B%E7%99%BA%E8%80%85%E3%81%AF%E3%80%81%E3%83%9D%E3%83%BC%E3%82%BF%E3%83%AB%E3%82%92%E9%85%8D%E5%82%99%E3%81%99%E3%82%8B%E3%81%A8%E3%81%8D%E3%80%81API%E3%82%92%E5%8D%98%E4%B8%80%E3%81%AE%E5%85%A5%E5%8F%A3%E3%81%A7%E6%8F%90%E4%BE%9B%E3%81%A7%E3%81%8D%E3%82%8B.xml)
