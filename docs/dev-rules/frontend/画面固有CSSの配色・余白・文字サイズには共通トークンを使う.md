# 画面固有CSSの配色・余白・文字サイズには共通トークンを使う

ルールID：`DEV-034` · [分野：画面・使いやすさ](README.md)

## 対象

画面ディレクトリの個別CSSの配色、背景、余白、間隔、フォント等が対象。配色と背景で標準の色名を直接指定しない。共通トークンの定義、ゼロ値、透明（transparent）、現在色の参照（currentColor）、継承は区別する。

## なぜ必要か

個別の値を固定すると、テーマやアクセシビリティの調整が一部の画面に反映されない。

## 判定ツール

画面固有のCSSで配色・余白・文字サイズを指定するときは共通トークンを使う。

- `tests/architecture/frontend/test_development_rules.py::test_feature_design_tokens`
- `tests/architecture/frontend/test_development_rules.py::test_feature_css_requires_tokens_for_named_colors`
