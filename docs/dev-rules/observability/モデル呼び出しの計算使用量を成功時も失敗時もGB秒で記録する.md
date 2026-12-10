# モデル呼び出しの計算使用量を成功時も失敗時もGB秒で記録する

ルールID：`DEV-168` · [分野：ログ・障害時の動作](README.md)

## 対象

モデルの処理時間と割当メモリーから得る計算使用量のログ。成功と失敗の両方を対象とし、費用や実測課金の値とは区別する。

## なぜ必要か

失敗分を記録しないと、失敗や再試行が増えた日の実際の使用量を過小に見積もり、処理が重くなった原因を探しづらくなります。

## 数値の根拠

処理秒数に、Lambdaの構成メモリ値を1024で割った量を掛けてGB秒として記録する。例えば構成メモリ2,048と処理時間0.25秒なら0.5 GB秒。プラットフォームの計算使用量と比較しやすくするためのログ契約であり、モデルの実メモリ消費量や請求明細の値ではない。数値予算の上限を定める規則ではない。

- [継手API：モデル処理区間と設定メモリから使用量を換算](https://github.com/tsuji-tomonori/tsugite-api/blob/5c01c20504e84ad3290d4ee366f914e977edfe2e/packages/model/src/model_runtime.py)
- [AWS Lambda公式：実行時間と割当メモリによる計算使用量](https://aws.amazon.com/lambda/pricing/)

## 判定ツール

モデル呼び出しの計算使用量を成否にかかわらずGB秒で記録する。

- `tests/architecture/model/test_development_rules.py::test_model_compute`
