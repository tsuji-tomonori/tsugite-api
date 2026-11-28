# 利用者は、アクセスログを調べるとき、リクエストIDを指定して問い合わせできる

判定　合格

対象コミット　`c66f33f9ed94a9463169010544b08d5df02a32fb`

[検証した要件と変更履歴](https://github.com/tsuji-tomonori/tsugite-api/blob/c66f33f9ed94a9463169010544b08d5df02a32fb/docs/requirements/items/%E5%88%A9%E7%94%A8%E8%80%85%E3%81%AF%E3%80%81%E3%82%A2%E3%82%AF%E3%82%BB%E3%82%B9%E3%83%AD%E3%82%B0%E3%82%92%E8%AA%BF%E3%81%B9%E3%82%8B%E3%81%A8%E3%81%8D%E3%80%81%E3%83%AA%E3%82%AF%E3%82%A8%E3%82%B9%E3%83%88ID%E3%82%92%E6%8C%87%E5%AE%9A%E3%81%97%E3%81%A6%E5%95%8F%E3%81%84%E5%90%88%E3%82%8F%E3%81%9B%E3%81%A7%E3%81%8D%E3%82%8B.md)

## 実行したテストと証跡

### 利用者が2ページ目の1件を開き、同じリクエストIDで質問と問い合わせを送れる。

`tests/e2e/browser/test_requirement_flows.py::test_access_log_detail_and_support`

結果　成功（10.336 秒）

選択した1件の時刻・結果・識別子

![選択した1件の時刻・結果・識別子](../screenshots/test_access_log_detail_and_support/log-detail.png)

### ログの詳細は共通のリクエストIDと主体・対象、時刻、処理時間、結果を確認できる。（正常な記録に開始・応答時刻とHTTP 200を示す）

`packages/frontend/tests/test_required_people_logs.py::test_access_log_detail[ok]`

結果　成功（0.005 秒）

実行したコマンド

```sh
/home/runner/work/tsugite-api/tsugite-api/.venv/bin/python -m pytest -q packages/frontend/tests --cov --cov-config=pyproject.toml --junitxml=artifacts/packages-frontend-tests.xml --given-md=artifacts/packages-frontend-tests.md --given-html=artifacts/packages-frontend-tests.html
```

実行結果

```text
packages/frontend/tests/test_required_people_logs.py::test_access_log_detail[ok]　成功
L67 成立　expected in text（10回）
```

### ログの詳細は共通のリクエストIDと主体・対象、時刻、処理時間、結果を確認できる。（接続先が利用できなかった記録にHTTP 503と理由を示す）

`packages/frontend/tests/test_required_people_logs.py::test_access_log_detail[service]`

結果　成功（0.001 秒）

実行したコマンド

```sh
/home/runner/work/tsugite-api/tsugite-api/.venv/bin/python -m pytest -q packages/frontend/tests --cov --cov-config=pyproject.toml --junitxml=artifacts/packages-frontend-tests.xml --given-md=artifacts/packages-frontend-tests.md --given-html=artifacts/packages-frontend-tests.html
```

実行結果

```text
packages/frontend/tests/test_required_people_logs.py::test_access_log_detail[service]　成功
L67 成立　expected in text（10回）
L69 成立　reason in text
```


[テスト実行記録（JUnit XML）](%E5%88%A9%E7%94%A8%E8%80%85%E3%81%AF%E3%80%81%E3%82%A2%E3%82%AF%E3%82%BB%E3%82%B9%E3%83%AD%E3%82%B0%E3%82%92%E8%AA%BF%E3%81%B9%E3%82%8B%E3%81%A8%E3%81%8D%E3%80%81%E3%83%AA%E3%82%AF%E3%82%A8%E3%82%B9%E3%83%88ID%E3%82%92%E6%8C%87%E5%AE%9A%E3%81%97%E3%81%A6%E5%95%8F%E3%81%84%E5%90%88%E3%82%8F%E3%81%9B%E3%81%A7%E3%81%8D%E3%82%8B.xml)
