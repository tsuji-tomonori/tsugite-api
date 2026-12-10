# FastAPIの業務ルートをAPI層に置き下位層から参照しない

ルールID：`DEV-111` · [分野：アーキテクチャ・責務](README.md)

## 対象

登録したFastAPIルートの定義元と、core・integrationsからapp.apis配下への依存が対象。アプリの登録入口app.mainに置くルートはテストが明示して認める。

## なぜ必要か

下位層がルーターを読むと、業務処理の再利用や単体テストがHTTP登録と結び付き、依存の循環を起こしやすい。

## 判定ツール

FastAPIに登録した業務ルートはapis配下で定義し、下位層からルーターを参照しない。

- `tests/architecture/backend/test_routes.py::test_route_handlers_belong_to_api_layer`
