# 配備するアプリケーションLambdaの入口に共通のログコンテキストを設定する

ルールID：`DEV-154` · [分野：ログ・障害時の動作](README.md)

## 対象

CDKの合成結果でアプリケーション用と分かるLambdaと、その実際のハンドラー。CDK管理のカスタムリソースなどと運用通知専用Lambdaは別扱い。

## なぜ必要か

ハンドラーの入口が共通の経路を通らないと、同じリクエスト識別子でAPIとLambdaのログを結べず、途中の失敗を追えません。

## 判定ツール

合成した全アプリ関数の実際の入口に、共通のログコンテキストが設定されている。

- `tests/architecture/infra/test_stack.py::test_lambda_handlers_use_trace_context`
