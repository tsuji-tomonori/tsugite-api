# AWSエミュレーターは合成済みテンプレートを使いモデル定義の変更はCDKでも検証する

ルールID：`DEV-115` · [分野：インフラ・配備](README.md)

## 対象

CDK設定、モデルの配布マニフェスト、AWSエミュレーターのポータル試験。配備入力を検査するVerifyの差分計画とインフラの単体試験。

## なぜ必要か

エミュレーターが合成結果を使わないと、検証用設定だけが通り、実際の配備でモデルが起動しない設定を見逃します。

## 判定ツール

AWSエミュレーターは合成済みテンプレートを使い、モデル定義の変更はCDKの単体テストでも検証する。

- `tests/architecture/core/test_ci_scope.py::test_emulator_and_model_manifest_verify_deployment_inputs`
