# 提供元APIとモデルワーカーのAWS接続に再試行回数を明示する

ルールID：`DEV-027` · [分野：インフラ・配備](README.md)

## 対象

提供元連携とモデル呼び出しの対象モジュールで生成するクライアントに限る。総試行回数は整数かつ1以上を確認するが、具体的な共通上限は規定しない。

## なぜ必要か

既定値に任せると環境ごとに待ち時間や失敗時の挙動が変わり、調査時に実行上限を見積もれない。

## 数値の根拠

提供元接続とチャットワーカー用Lambdaのbotocore設定は、現在どちらもtotal_max_attempts=1。最初の1回を含むためSDK自動再試行は0回。CIの規則は1固定ではなく、1以上の整数で総試行回数を明示すること。失敗時の再送責任を暗黙のSDK既定値に委ねない。AWSの指針は再試行の重複・負荷増を防ぐ考え方と値の意味の根拠で、1回をこの2経路に選んだ定量検討は確認できていない。

- [継手API：提供元接続のSDK設定](https://github.com/tsuji-tomonori/tsugite-api/blob/5c01c20504e84ad3290d4ee366f914e977edfe2e/packages/backend/src/app/integrations/upstream.py)
- [継手API：チャットワーカー用LambdaのSDK設定](https://github.com/tsuji-tomonori/tsugite-api/blob/5c01c20504e84ad3290d4ee366f914e977edfe2e/packages/backend/src/app/core/chat_jobs.py)
- [Boto3公式：総試行回数は最初の呼び出しを含む](https://docs.aws.amazon.com/boto3/latest/guide/retries.html)
- [Amazon Builders’ Library：タイムアウト・再試行・バックオフ](https://aws.amazon.com/builders-library/timeouts-retries-and-backoff-with-jitter/)

## 判定ツール

提供元APIとモデルワーカー用LambdaのAWS接続には明示的な再試行回数を設定する。

- `tests/architecture/core/test_development_policy.py::test_external_retry_policy`
