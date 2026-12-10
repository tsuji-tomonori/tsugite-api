# DB移行や配備設定だけのPRにも要件への影響がない理由を書く

ルールID：`DEV-135` · [分野：要件・設計書・操作ガイド](README.md)

## 対象

要件を更新せずDB移行や配備設定を変更するPRの本文。アプリケーションコードの変更がない場合も対象。

## なぜ必要か

列制約や配備設定の変更だけでも、保存できるデータや到達できる機能が変わるため、単なる環境内の変更とはみなせません。

## 判定ツール

DB移行や配備設定だけの差分でも要件が変わらない理由を求める。

- `tests/architecture/core/test_requirement_maintenance.py::test_data_and_deployment_change_declares_impact`
