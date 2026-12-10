# 同じSVGパスは画面へ重複埋め込みせず共有する

ルールID：`DEV-038` · [分野：画面・使いやすさ](README.md)

## 対象

公開HTMLと配布Pythonに埋め込んだSVGのパス文字列が対象。空白差を除いて比較する。外部SVGと動的生成は対象外。

## なぜ必要か

同じアイコンを複製すると、修正箇所が分散し、一部だけ古い形が残る。

## 判定ツール

画面のHTMLとPythonテンプレート内に同じSVGパスを重複して埋め込まない。

- `tests/architecture/frontend/test_development_rules.py::test_unique_inline_icons`
