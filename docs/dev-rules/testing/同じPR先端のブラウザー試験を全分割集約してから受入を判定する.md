# 同じPR先端のブラウザー試験を全分割集約してから受入を判定する

ルールID：`DEV-119` · [分野：テスト・品質・CI](README.md)

## 対象

Verifyのブラウザー試験と集約、入力ラベル、ガイド、要件別証跡の判定。PRでは4分割し、集約時に同じコミットで収集し直す。ブラウザー試験を選択した場合に適用する。

## なぜ必要か

一方の分割だけで判定したり、別のコードの結果を混ぜたりすると、その変更で失敗した業務手順が証跡に表れません。

## 数値の根拠

VerifyのPRブラウザー試験は3組でも35分の枠を超えて収集済みの検査を完走できなかった記録がある。4組に分けても判定は同じ先端の全組の成功を必須とする。4組での所要時間は正式CIで確認する。mainの定期計測の分割数や時間枠は変更しない。

- [継手API：ブラウザー検査の並列実行と全組判定](https://github.com/tsuji-tomonori/tsugite-api/blob/5c01c20504e84ad3290d4ee366f914e977edfe2e/.github/workflows/check.yml)
- [継手API：同じ先端の全分割結果を要求するテスト](https://github.com/tsuji-tomonori/tsugite-api/blob/5c01c20504e84ad3290d4ee366f914e977edfe2e/tests/architecture/core/test_ci_scope.py)

## 判定ツール

ブラウザー分割を同じ先端で実行し、全組の合算後に必須項目と要件別証跡を判定する。

- `tests/architecture/core/test_ci_scope.py::test_browser_shards_are_required_before_acceptance`
