# pytestのスキップ理由には追跡Issue番号を記載する

ルールID：`DEV-043` · [分野：テスト・品質・CI](README.md)

## 対象

パッケージ・テスト配下のtestファイルとconftestにあるpytest.skip・skip・skipifが対象。xfailや他ランナーは対象外。

## なぜ必要か

確認先がなければスキップが長期間残り、CIの成功が実際の検査範囲より広く見える。

## 判定ツール

pytestのスキップ理由に追跡Issue番号を記載し、条件や他の引数の番号を理由に数えない。

- `tests/architecture/core/test_development_policy.py::test_skip_issue`
- `packages/tools/tests/test_dev_rules.py::test_skip_issue_tracks_the_reason_argument`
