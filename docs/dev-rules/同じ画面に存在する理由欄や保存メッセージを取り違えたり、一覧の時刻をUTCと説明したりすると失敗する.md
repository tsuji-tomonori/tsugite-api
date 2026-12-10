# 同じ画面に存在する理由欄や保存メッセージを取り違えたり、一覧の時刻をUTCと説明したりすると失敗する。

ルールID：`DEV-149`

## 判定ツール

- `tests/architecture/frontend/test_guide_wording.py::test_guide_explains_review_outcomes_and_time_basis`
