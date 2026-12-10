# 配備用のCedar認可ポリシーを公開OpenAPIから生成する

ルールID：`DEV-077` · [分野：認証・認可・データ保護](README.md)

## 対象

FastAPIの公開OpenAPIをJSONとして読み直して生成するポータル用と呼び出し用Cedarが対象。配備原本とバイト一致を確認し、未定義属性では既存出力を変えない。これだけで配備済みの稼働状態は検査しない。

## なぜ必要か

公開仕様と実際に配備する認可規則の内容がずれると、意図しないアクセス許可や拒否が起きる。

## 判定ツール

公開するOpenAPIをJSONで読み直し、再生成した全ポリシーと配備原本をバイト単位で照合する。

- `tests/architecture/tools/test_generated_files.py::test_generated_cedar_matches_openapi`
- `tests/architecture/tools/test_generated_files.py::test_cedar_generation_reads_conditions_and_rejects_unknown_attributes`
