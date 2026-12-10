# Verifyは差分計画で選んだ検査だけを起動する

ルールID：`DEV-116` · [分野：テスト・品質・CI](README.md)

## 対象

Verifyで差分計画に基づいて分岐するCDK合成、AWSエミュレーター、ブラウザー、パッケージ別単体試験など。別途常時必須の判定を省く規則ではない。

## なぜ必要か

ワークフローが差分判定の結果を無視すると、不要な処理が毎回起きたり、逆に必要な変更が試験されなかったりします。

## 判定ツール

Verifyが差分判定の出力を使い、対象外のCDK合成・AWS・ブラウザー・単体テストを起動しない。

- `tests/architecture/core/test_ci_scope.py::test_workflow_runs_expensive_steps_only_for_selected_outputs`
