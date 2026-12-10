# FastAPIに登録した業務ルートはapis配下で定義し、下位層からルーターを参照しない。

ルールID：`DEV-111`

## 判定ツール

- `tests/architecture/backend/test_routes.py::test_route_handlers_belong_to_api_layer`
