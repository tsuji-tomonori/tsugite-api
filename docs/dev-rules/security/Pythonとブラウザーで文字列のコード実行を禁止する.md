# Pythonとブラウザーで文字列のコード実行を禁止する

ルールID：`DEV-023` · [分野：認証・認可・データ保護](README.md)

## 対象

配布Pythonのeval・execと公開JavaScriptのeval・Functionの既知呼び出しが対象。データとして解析する処理や非公開のテストは別。

## なぜ必要か

文字列から実行内容を作ると、実際に何が動くかをレビューや静的解析で把握しにくい。

## 判定ツール

Pythonとブラウザーで文字列をコードとして評価しない。

- `tests/architecture/core/test_development_policy.py::test_no_python_eval`
- `tests/architecture/frontend/test_development_rules.py::test_javascript_evaluation`
