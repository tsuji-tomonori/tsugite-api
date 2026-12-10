# 共通ログのwheelを外部依存のない独立した配布物にする

ルールID：`DEV-100` · [分野：アーキテクチャ・責務](README.md)

## 対象

loggingパッケージのプロジェクト依存と対象ソースにある直接importを照合し、標準ライブラリと自パッケージのみを認める。バックエンドや他パッケージでの利用可否を実環境で測る試験ではない。

## なぜ必要か

利用側の配布物の中へバックエンドや不要なSDKが引き込まれると、起動や更新の影響範囲が広がる。

## 判定ツール

共通ログのwheelがバックエンドを含む他の配布単位に依存せずに使える。

- `tests/architecture/logging/test_distribution.py::test_logging_library_is_standalone`
