# 利用者は、初回ログインのとき、QRコードで認証アプリを登録できる

判定　合格

対象コミット　`fbd3c6ebe3106d83605b6a738f0b0fcd8d5201a8`

[検証した要件と変更履歴](https://github.com/tsuji-tomonori/tsugite-api/blob/fbd3c6ebe3106d83605b6a738f0b0fcd8d5201a8/docs/requirements/items/%E5%88%A9%E7%94%A8%E8%80%85%E3%81%AF%E3%80%81%E5%88%9D%E5%9B%9E%E3%83%AD%E3%82%B0%E3%82%A4%E3%83%B3%E3%81%AE%E3%81%A8%E3%81%8D%E3%80%81QR%E3%82%B3%E3%83%BC%E3%83%89%E3%81%A7%E8%AA%8D%E8%A8%BC%E3%82%A2%E3%83%97%E3%83%AA%E3%82%92%E7%99%BB%E9%8C%B2%E3%81%A7%E3%81%8D%E3%82%8B.md)

## 実行したテストと証跡

### 登録用QRを先に表示し、設定コードを開いてコピー・再収納してから登録できる。

`tests/e2e/browser/test_portal.py::test_mfa_registration_codes`

結果　成功（3.903 秒）

認証アプリ登録の初期表示（テスト用QR）

![認証アプリ登録の初期表示（テスト用QR）](../screenshots/login/mfa-qr.png)

### 認証アプリに渡す利用者名・発行元・設定コードが一致し、手入力欄は閉じている。

`packages/frontend/tests/test_required_guide_home.py::test_registration_qr_matches_manual_code`

結果　成功（0.007 秒）

実行したコマンド

```sh
/home/runner/work/tsugite-api/tsugite-api/.venv/bin/python -m pytest -q packages/frontend/tests --cov --cov-config=pyproject.toml --junitxml=artifacts/packages-frontend-tests.xml --given-md=artifacts/packages-frontend-tests.md --given-html=artifacts/packages-frontend-tests.html
```

実行結果

```text
packages/frontend/tests/test_required_guide_home.py::test_registration_qr_matches_manual_code　成功
L640 成立　(uri.scheme, uri.netloc, unquote(uri.path)) == ('otpauth', 'totp', '/継手API:試験+qr@example.test')
L645 成立　parse_qs(uri.query) == {'issuer': ['継手API'], 'secret': [secret]}
L647 成立　not details.hasAttribute('open')
L648 成立　visible_text(details.getElementsByTagName('code')[0]) == secret
L649 成立　details.getElementsByTagName('button')[0].getAttribute('type') == 'button'
```


[テスト実行記録（JUnit XML）](%E5%88%A9%E7%94%A8%E8%80%85%E3%81%AF%E3%80%81%E5%88%9D%E5%9B%9E%E3%83%AD%E3%82%B0%E3%82%A4%E3%83%B3%E3%81%AE%E3%81%A8%E3%81%8D%E3%80%81QR%E3%82%B3%E3%83%BC%E3%83%89%E3%81%A7%E8%AA%8D%E8%A8%BC%E3%82%A2%E3%83%97%E3%83%AA%E3%82%92%E7%99%BB%E9%8C%B2%E3%81%A7%E3%81%8D%E3%82%8B.xml)
