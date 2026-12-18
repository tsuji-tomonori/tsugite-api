# 同じPR先端のブラウザー試験を全分割集約してから受入を判定する

ルールID：`DEV-119` · [分野：テスト・品質・CI](README.md)

## 対象

Verifyのブラウザー試験と集約、入力ラベル、ガイド、要件別証跡の判定。PRでは3分割し、集約時に同じコミットで収集し直す。ブラウザー試験を選択した場合に適用する。

## なぜ必要か

一方の分割だけで判定したり、別のコードの結果を混ぜたりすると、その変更で失敗した業務手順が証跡に表れません。

## 数値の根拠

現在のCIではブラウザーケースをシャード0・1の2組に分け、同じPR先端で全組を実行してから集約する。分割は待ち時間を短くするためのCI実行構成で、判定は一部だけの成功を受け付けない。2組を最適とする比較結果や一般基準は確認できていない。

- [継手API：ブラウザー検査の並列実行と全組判定](https://github.com/tsuji-tomonori/tsugite-api/blob/5c01c20504e84ad3290d4ee366f914e977edfe2e/.github/workflows/check.yml)
- [継手API：同じ先端の全分割結果を要求するテスト](https://github.com/tsuji-tomonori/tsugite-api/blob/5c01c20504e84ad3290d4ee366f914e977edfe2e/tests/architecture/core/test_ci_scope.py)

## 判定ツール

ブラウザー分割を同じ先端で実行し、全組の合算後に必須項目と要件別証跡を判定する。

- `tests/architecture/core/test_ci_scope.py::test_browser_shards_are_required_before_acceptance`
