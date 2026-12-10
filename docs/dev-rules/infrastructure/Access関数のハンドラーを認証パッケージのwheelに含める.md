# Access関数のハンドラーを認証パッケージのwheelに含める

ルールID：`DEV-108` · [分野：インフラ・配備](README.md)

## 対象

CDKのAccess関数のモジュール・関数名をapi-authのwheel設定とソースの関数定義に照合する。他のLambda全体や実配備の起動確認はこの検査の対象外。

## なぜ必要か

CDKで指す入口が配布物に存在しないと、デプロイは通ってもAPIアクセス認可が実行時に失敗する。

## 判定ツール

CDKのAccess関数に指定したモジュールと関数が認証パッケージの配布対象にある。

- `tests/architecture/api-auth/test_entrypoint.py::test_authorizer_handler_belongs_to_api_auth`
