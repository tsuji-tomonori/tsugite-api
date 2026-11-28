# 利用者は、URLを直接指定するとき、利用できるAPIキーを選択して呼び出すことができる

判定　合格

対象コミット　`ed2219cd4de1a18762055e8a3db74b8061b6ec7d`

[検証した要件と変更履歴](https://github.com/tsuji-tomonori/tsugite-api/blob/ed2219cd4de1a18762055e8a3db74b8061b6ec7d/docs/requirements/items/%E5%88%A9%E7%94%A8%E8%80%85%E3%81%AF%E3%80%81URL%E3%82%92%E7%9B%B4%E6%8E%A5%E6%8C%87%E5%AE%9A%E3%81%99%E3%82%8B%E3%81%A8%E3%81%8D%E3%80%81%E5%88%A9%E7%94%A8%E3%81%A7%E3%81%8D%E3%82%8BAPI%E3%82%AD%E3%83%BC%E3%82%92%E9%81%B8%E6%8A%9E%E3%81%97%E3%81%A6%E5%91%BC%E3%81%B3%E5%87%BA%E3%81%99%E3%81%93%E3%81%A8%E3%81%8C%E3%81%A7%E3%81%8D%E3%82%8B.md)

## 実行したテストと証跡

### 本人の有効な個人キーと利用可能な共有キーだけを候補にする。

`packages/frontend/tests/test_api_client.py::test_manual_key_eligibility`

結果　成功（0.002 秒）

実行したコマンド

```sh
/home/runner/work/tsugite-api/tsugite-api/.venv/bin/python -m pytest -q packages/frontend/tests --cov --cov-config=pyproject.toml --junitxml=artifacts/packages-frontend-tests.xml --given-md=artifacts/packages-frontend-tests.md --given-html=artifacts/packages-frontend-tests.html
```

実行結果

```text
packages/frontend/tests/test_api_client.py::test_manual_key_eligibility　成功
L194 成立　eligible(key, me)
L195 成立　eligible(dict(key, project='my-space', mode='bearer'), me)
L196 成立　eligible(dict(key, kind='shared', creator='other', users=['alice'], mode='system'), me)
L205 成立　not eligible({**key, **changes}, me)（6回）
```

### キーを選ぶと呼び出しURLと認証ヘッダーの重複を確認してから、選択したキーを交換する。

`packages/frontend/tests/test_api_client.py::test_manual_key_checks_destination_before_exchange`

結果　成功（0.004 秒）

実行したコマンド

```sh
/home/runner/work/tsugite-api/tsugite-api/.venv/bin/python -m pytest -q packages/frontend/tests --cov --cov-config=pyproject.toml --junitxml=artifacts/packages-frontend-tests.xml --given-md=artifacts/packages-frontend-tests.md --given-html=artifacts/packages-frontend-tests.html
```

実行結果

```text
packages/frontend/tests/test_api_client.py::test_manual_key_checks_destination_before_exchange　成功
L226 期待した例外　pytest.raises(manual.client.InputError, match='呼び出しURL')（12回）
L231 期待した例外　pytest.raises(manual.client.InputError, match='ヘッダー')（8回）
L237 成立　opts['headers'] == {'accept': 'application/json', 'Authorization': 'Bearer delegated'}
L238 成立　(opts['mode'], opts['redirect'], opts['credentials']) == ('same-origin', 'error', 'omit')
```

### 従来キーは本人がログインしている場合だけキーIDと本人のトークンで送信する。

`packages/frontend/tests/test_api_client.py::test_manual_legacy_key_uses_id`

結果　成功（0.002 秒）

実行したコマンド

```sh
/home/runner/work/tsugite-api/tsugite-api/.venv/bin/python -m pytest -q packages/frontend/tests --cov --cov-config=pyproject.toml --junitxml=artifacts/packages-frontend-tests.xml --given-md=artifacts/packages-frontend-tests.md --given-html=artifacts/packages-frontend-tests.html
```

実行結果

```text
packages/frontend/tests/test_api_client.py::test_manual_legacy_key_uses_id　成功
L254 期待した例外　pytest.raises(manual.client.InputError, match='ログイン')（2回）
L257 成立　opts['headers'] == {'Authorization': 'Bearer session', 'X-Tsugite-Key-Id': 'selected', 'X-Tsugite-Screen': 'console'}（2回）
```

### OpenAPIの型からパス・クエリ・JSONを入力し、選択したキーでHTTPSの送料計算を実行する

`tests/e2e/browser/test_api_docs.py::test_openapi_key_console`

結果　成功（11.816 秒）

配送用キーを選び、秘密値を入力せずに直接指定したURLから送料を取得

![配送用キーを選び、秘密値を入力せずに直接指定したURLから送料を取得](../screenshots/api-docs/console-url-key.png)

```text
ブラウザーのAPI Docsで個人キーを選び、パス・クエリ・JSON本文を入力。HTTPS接続先で受け取った3個に対し1,050円を計算。応答と接続先のリクエストIDを照合し、キー失効後の転送が0件であることを確認。
```


[テスト実行記録（JUnit XML）](%E5%88%A9%E7%94%A8%E8%80%85%E3%81%AF%E3%80%81URL%E3%82%92%E7%9B%B4%E6%8E%A5%E6%8C%87%E5%AE%9A%E3%81%99%E3%82%8B%E3%81%A8%E3%81%8D%E3%80%81%E5%88%A9%E7%94%A8%E3%81%A7%E3%81%8D%E3%82%8BAPI%E3%82%AD%E3%83%BC%E3%82%92%E9%81%B8%E6%8A%9E%E3%81%97%E3%81%A6%E5%91%BC%E3%81%B3%E5%87%BA%E3%81%99%E3%81%93%E3%81%A8%E3%81%8C%E3%81%A7%E3%81%8D%E3%82%8B.xml)
