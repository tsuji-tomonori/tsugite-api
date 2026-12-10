# Verifyで形式仕様と実装を照合し対象コミットの証跡を保存する

ルールID：`DEV-096` · [分野：形式検証・証跡の再生](README.md)

## 対象

Verifyの必須formalジョブで一覧とケースの再生成、モデル検査、実装再生、分類・検証レポートの保存と集約側への引き渡しを確認する。配備後の実運用結果を形式証跡で代用しない。

## なぜ必要か

モデルだけを実行して実装との比較を省略したり、別コミットの証跡を集約したりする抜けを防ぐ。

## 判定ツール

Verifyが一覧と操作列を再生成し、モデル検査・実装再生と証跡の保存を毎回実行する。

- `tests/architecture/core/test_formal_contracts.py::test_verify_runs_models_and_replays`
