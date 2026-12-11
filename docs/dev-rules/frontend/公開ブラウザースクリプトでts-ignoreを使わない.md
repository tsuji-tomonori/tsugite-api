# 公開ブラウザースクリプトでts-ignoreを使わない

ルールID：`DEV-041` · [分野：画面・使いやすさ](README.md)

## 対象

Git管理の公開JavaScriptのコメントに含まれるts-ignoreが対象。他の抑止手段全体まで禁止する規則ではない。

## なぜ必要か

型エラーを行ごと抑止すると、元の不一致だけでなく後から加わる誤りも通知されない。

## 判定ツール

ブラウザースクリプトでts-ignoreによる型エラーの抑止を使用しない。

- `tests/architecture/frontend/test_development_rules.py::test_type_suppression`
- `tests/architecture/frontend/test_development_rules.py::test_public_javascript_rejects_only_type_directive_comments`
