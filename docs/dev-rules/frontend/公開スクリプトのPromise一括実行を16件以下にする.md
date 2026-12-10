# 公開スクリプトのPromise一括実行を16件以下にする

ルールID：`DEV-013` · [分野：画面・使いやすさ](README.md)

## 対象

公開JavaScriptのPromise.all・allSettled・any・raceに渡す固定配列が対象。配列展開を使わず、個々の非同期処理は対象外。

## なぜ必要か

可変長の一括実行は、入力件数の増加に応じて通信を同時に起動し、画面と接続先に負荷が集中する。

## 数値の根拠

上限は公開JavaScriptのPromise.all、allSettled、any、raceの各呼び出しにつき固定配列16要素。動的配列とスプレッドも許可しない。1回のまとめ実行で仕事を過剰に積まないためのリポジトリ方針であり、通信の同時接続数や複数バッチの合計ではない。ECMAScriptの集約API自体は実行枠を設定しない。16を選んだ負荷試験・外部基準は確認できていない。

- [継手API：公開JavaScriptのPromise集約を検査する実装](https://github.com/tsuji-tomonori/tsugite-api/blob/5c01c20504e84ad3290d4ee366f914e977edfe2e/tests/architecture/frontend/development_rules.cjs)
- [継手API：16要素の初期設定](https://github.com/tsuji-tomonori/tsugite-api/commit/c9cd2b911c0a83b76ab609c692363a78f55c59b1)
- [ECMAScript仕様：Promise.allの集約動作](https://tc39.es/ecma262/multipage/control-abstraction-objects.html#sec-promise.all)

## 判定ツール

公開スクリプトのPromise一括実行を最大16件に制限する。

- `tests/architecture/frontend/test_development_rules.py::test_bounded_promises`
