# 商品を保存する画面はAPIの必須項目を入力または既定値で満たす

ルールID：`DEV-150` · [分野：画面・使いやすさ](README.md)

## 対象

商品登録・編集の画面と保存APIの必須項目。入力欄、自動補完、固定値、既存値の引き継ぎを区別する。新規のスラッグと編集時の扱いも対象。

## なぜ必要か

APIで必須項目を増やしても画面に反映しないと、表示された入力をすべて埋めても保存できなくなります。

## 判定ツール

保存APIの必須項目が増えたときは自動補完・固定値・画面入力の対応を見直す。

- `tests/architecture/frontend/test_input_labels.py::test_listing_required_fields_match_save_contract`
