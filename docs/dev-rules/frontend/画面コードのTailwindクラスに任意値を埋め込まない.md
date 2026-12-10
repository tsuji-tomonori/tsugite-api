# 画面コードのTailwindクラスに任意値を埋め込まない

ルールID：`DEV-033` · [分野：画面・使いやすさ](README.md)

## 対象

画面の配布Pythonに含まれるTailwind任意値形式の文字列が対象。共通クラスと別規則で扱う個別CSSは対象外。

## なぜ必要か

画面ごとに任意値を持つと同じ部品の見た目がそろわず、一括で変更しにくい。

## 判定ツール

画面コードのCSSクラスにTailwindの任意値ユーティリティを埋め込まない。

- `tests/architecture/frontend/test_development_rules.py::test_no_arbitrary_utilities`
