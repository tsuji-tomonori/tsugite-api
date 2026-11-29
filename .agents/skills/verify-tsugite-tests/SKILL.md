---
name: verify-tsugite-tests
description: 継手APIで単体テスト、E2E、CDKテストを追加・変更・実行する際に、対象テストとミューテーションテストで検証する。
---

# 継手APIのテストを検証する

1. テスト関数の先頭に、確認する条件と期待結果が伝わる日本語の1行docstringを書く。パラメーターごとの違いは、既存のテストIDを保ち、各 pytest.param に pytest.mark.case_detail("日本語の説明") を指定する。
2. 影響範囲に応じて task test:agent、task test:model、task test:backend、task test:frontend、task test:infra を実行する。利用者の導線を変更した場合は task test:e2e、AWSサービス連携に影響する場合は task test:aws も実行する。
3. 通常のテストが通ったら、ローカルで task test:mutation を実行する。対象層だけを実行する場合は task test:mutation -- --layer frontend のように指定する。今の変更を代表するミューテーションが登録されていなければ、一時コピーに対する変異と対象テストを packages/tools/testing/mutation_test.py に追加する。
4. 変更前の実装で成功し、変異した実装で対象テストが期待する理由で失敗することを確認する。生き残った変異は、既存動作と等価か、テストのアサーションが足りないかを確認する。収集エラー、実行環境のエラーやタイムアウトは検出に数えない。
5. テスト結果には実行した層、変異の検出数、確認できなかった項目を記録する。PRでは変更した実装・テストに対応する層のCI成果物を確認し、定期検証では全層を実行する。
6. 受入テストの変更・移動時は、[要件原本](../../../docs/requirements/items/)の関数名と成功時の画像名を更新する。`python -m packages.tools.testing.requirement_evidence --check` を実行し、PRのVerifyで対応する要件の判定を確認する。

7. 方針に状態遷移や許可条件を追加したら、原本の該当段落からQuintケースと観測用のpytestを指定する。tests/formal/README.md の手順で履歴を再生成し、許可・拒否をそれぞれ観測する。権限・承認・状態遷移などの変更は、同じPRで段落から参照するQuintケースまたはその操作を更新し、再生成した当該ケースの入力・期待状態の差分を確認する。表示のみの変更は「表示のみ：」、開発者向けのCI・ビルドは「開発工程：」に続けて実装で観測する理由を書き、受入テストを指定する。コミット後に `python -m packages.tools.design.formal_changes --base origin/main` を実行する。
