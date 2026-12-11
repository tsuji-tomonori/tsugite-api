# キャッシュにかかわらず合成とAWS検証を実行しバックエンドの単体試験を別ジョブで一度だけ実行する

ルールID：`DEV-120` · [分野：テスト・品質・CI](README.md)

## 対象

Verifyで対象になった合成・AWSエミュレーター検証とバックエンド単体試験。ネイティブのコンパイルキャッシュは処理の再利用だけに使う。

## なぜ必要か

ビルドキャッシュだけでは現在の配備物が動くことは分かりません。単体試験を重複起動すると待ち時間が増え、どの結果が必須かも不明瞭になります。

## 判定ツール

コンパイルキャッシュの有無によらず合成・AWS検証を実行し、バックエンド単体を独立ジョブで一度だけ実行する。

- `tests/architecture/core/test_ci_scope.py::test_native_cache_and_backend_parallelism_keep_required_checks`
- `packages/tools/tests/test_ci_scope.py::test_parallel_package_reports_are_combined_without_rerunning`
