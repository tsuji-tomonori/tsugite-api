# 画面にHTML文字列を直接挿入せず安全なDOM操作を使う

ルールID：`DEV-022` · [分野：認証・認可・データ保護](README.md)

## 対象

公開JavaScriptとフロントエンドの配布Pythonで、HTMLを挿入するAPIや属性への直接代入が対象。文字列のテキスト表示と固定のHTML資材は対象外。

## なぜ必要か

表示したい文字列をHTMLとして解釈すると、想定していない内容が画面構造に反映される。

## 判定ツール

画面にはHTML文字列を直接挿入せず、安全なDOM操作を使う。

- `tests/architecture/frontend/test_development_rules.py::test_html_insertion`
