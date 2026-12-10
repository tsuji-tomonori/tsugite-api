# HTTPルートは設定モジュールを通して設定を取得する

ルールID：`DEV-021` · [分野：アーキテクチャ・責務](README.md)

## 対象

ポータルAPIルート配下のos.environ・os.getenvの直接参照とインポートが対象。設定モジュール内の環境変数の読み取りは対象外。

## なぜ必要か

ルートごとに既定値や型変換を書くと、同じ設定でも呼び出す操作によって振る舞いが変わる。

## 判定ツール

HTTPルートの設定取得は設定モジュールを経由する。

- `tests/architecture/core/test_development_policy.py::test_route_environment`
