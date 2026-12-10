# Pythonの外部HTTP接続と単発要求に有限のタイムアウトを指定する

ルールID：`DEV-014` · [分野：コードの書き方・型](README.md)

## 対象

配布Pythonの既知のurllib・HTTPXクライアント生成とHTTPX・Requestsの単発要求を調べる。明示指定が対象で、固定秒数は規定しない。

## なぜ必要か

接続先が応答しないと要求が終わらず、実行枠を占有する。失敗として戻る時間を明確にする。

## 数値の根拠

規則は対象クライアント生成・単発呼び出しにtimeout引数を明示することで、一律の秒数は定めない。例えば提供元へのHTTPS接続確認は4秒・実呼び出しは12秒、推論用ローカルHTTPのヘルス確認は1秒・生成は30秒。HTTPXの値は接続・読み取り等のタイムアウトで、要求全体の経過時間保証ではない。短い確認と処理を伴う通信を分ける設計例で、各秒数の選定を裏付ける測定は確認できていない。

- [継手API：提供元APIの接続確認・実呼び出し](https://github.com/tsuji-tomonori/tsugite-api/blob/5c01c20504e84ad3290d4ee366f914e977edfe2e/packages/backend/src/app/integrations/upstream.py)
- [継手API：モデルプロセスのヘルス確認・生成](https://github.com/tsuji-tomonori/tsugite-api/blob/5c01c20504e84ad3290d4ee366f914e977edfe2e/packages/model/src/completion.py)
- [HTTPX公式：接続・読み取りなどのタイムアウト](https://www.python-httpx.org/advanced/timeouts/)
- [Amazon Builders’ Library：タイムアウト・再試行・バックオフ](https://aws.amazon.com/builders-library/timeouts-retries-and-backoff-with-jitter/)

## 判定ツール

Pythonの外部HTTPクライアント生成と単発リクエストに明示的なタイムアウトを指定する。

- `tests/architecture/core/test_development_policy.py::test_transport_timeout`
