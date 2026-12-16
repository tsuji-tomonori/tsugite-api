# PR本文の変更も要件差分を検査し同じ先端の受入証跡を作る

ルールID：`DEV-134` · [分野：テスト・品質・CI](README.md)

## 対象

VerifyとPR acceptanceでの件名・本文・比較元の扱い。本文編集だけの場合も含み、PR先端の検証結果と要件別証跡を結び付ける。比較元との分岐点と変更後の要件・受入条件の固定IDを照合し、消えたIDはPR本文の廃止区分、対象と理由に対応付ける。廃止自体の承認はレビューで行う。

## なぜ必要か

説明だけを変えた際に検査を通さないと、機能追加や要件への影響について異なる記載のまま、古い証跡でマージできます。件数が同じでも、固定IDを置き換えると既存要件が検査から外れるため、廃止は対象と理由を明示して判断できるようにします。

## 判定ツール

PRの本文変更でも要件差分を検査し、同一コミットで受入テストの証跡を生成する。固定IDの無申告消失は、件数が同じでも拒否する。廃止申告は今回消えたIDと理由だけを受け付け、固定IDを保つ文言改訂、すでに廃止されたID、比較元だけでの並行追加には廃止申告を求めない。

- `tests/architecture/core/test_requirement_maintenance.py::test_pull_request_checks_requirements_and_evidence`
- `tests/architecture/core/test_requirement_retirement.py::test_stable_requirement_ids_reject_unreported_retirement`
- `tests/architecture/core/test_requirement_retirement.py::test_requirement_retirement_requires_exact_explicit_scope`
- `tests/architecture/core/test_requirement_retirement.py::test_requirement_retirement_does_not_reopen_prior_decisions`
- `tests/architecture/core/test_requirement_retirement.py::test_requirements_do_not_treat_a_parallel_addition_as_retired`
