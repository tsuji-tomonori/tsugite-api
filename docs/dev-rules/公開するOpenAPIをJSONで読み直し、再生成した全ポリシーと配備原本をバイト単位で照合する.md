# 公開するOpenAPIをJSONで読み直し、再生成した全ポリシーと配備原本をバイト単位で照合する。

ルールID：`DEV-077`

## 判定ツール

- `tests/architecture/tools/test_generated_files.py::test_generated_cedar_matches_openapi`
- `tests/architecture/tools/test_generated_files.py::test_cedar_generation_reads_conditions_and_rejects_unknown_attributes`
