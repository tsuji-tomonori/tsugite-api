# DB定義・履歴検索・測定コードの変更時に大量データ試験を必須実行して結果を保存する

ルールID：`DEV-138` · [分野：テスト・品質・CI](README.md)

## 対象

DB移行と定義、該当する監査・アクセスログ・メトリクスAPI、負荷試験とスキーマ準備のコード。Verifyの差分判定で該当する場合に、既定件数でローカルPostgreSQLを測定する。本番データには触れない。

## なぜ必要か

小さなデータでは検索計画の違いが表れづらく、測定結果を保存しなければ、何が合否を変えたのか再確認できません。

## 数値の根拠

必須CIの合成データはローカルPostgreSQLの監査履歴・呼び出し履歴に各1,000万行、合計2,000万行。ローカル調査用引数の下限は各5万行だが、必須CIはこの引数で縮小しない。少数データでは見えにくい全件走査や深いページ取得の劣化を発見するための当リポジトリの試験容量。導入時のローカルとCIで2,000万行を処理した実績はあるが、本番の件数や一般標準の必須件数ではない。

- [継手API：2,000万行の初回測定とCI証跡](https://github.com/tsuji-tomonori/tsugite-api/pull/130)
- [継手API：各表の既定行数とローカル用の下限](https://github.com/tsuji-tomonori/tsugite-api/blob/5c01c20504e84ad3290d4ee366f914e977edfe2e/tests/support/database_scale.py)
- [PostgreSQL：EXPLAINとデータ分布による実行計画](https://www.postgresql.org/docs/current/using-explain.html)

## 判定ツール

DDLと測定コードの変更を判定し、大量データ検証を必須ジョブで実行して測定結果を保存する。

- `tests/architecture/database/test_table_contracts.py::test_database_scale_gate`
- `tests/architecture/database/test_table_contracts.py::test_database_scale_default_reaches_both_stages`
