# 共通の一覧表とスクロール表の上下に8px以上の余白を設ける

ルールID：`DEV-147` · [分野：画面・使いやすさ](README.md)

## 対象

フロントエンドの共通スタイルにある通常の一覧表と、スクロール可能な表の上下のマージン。ページ内にあるすべての独自要素を対象とする規則ではない。

## なぜ必要か

表と周囲の操作が密着すると、どの操作がどの表に対応しているか見分けにくくなります。共通の余白を設けると画面を変えても区切りを見つけられます。

## 数値の根拠

通常スタイルでは一覧表.resource-tableとスクロール表.table-scrollの上下にそれぞれ8 CSSピクセル以上を確保する。#163で表と外側の作成操作が接していた問題を直し、320・768・1,440 CSSピクセル幅で開閉前後とも8 CSSピクセルを実測した。8は本製品の共通レイアウト基準で、Material Designの8dpグリッドは整列の参考にすぎず、CSSピクセルやこの最小値を規定しない。

- [継手API：表の前後の8pxを実測した修正](https://github.com/tsuji-tomonori/tsugite-api/pull/163)
- [継手API：一覧表とスクロール表の共通CSS](https://github.com/tsuji-tomonori/tsugite-api/blob/5c01c20504e84ad3290d4ee366f914e977edfe2e/packages/frontend/src/web_app/components/list_layout.css)
- [Material Design：レイアウトを整列させる8dpグリッド](https://m2.material.io/design/layout/understanding-layout.html)

## 判定ツール

共通の一覧表とスクロール表の上下に、通常のスタイルで最低8pxを確保する。

- `tests/architecture/frontend/test_frontend_screens.py::test_table_containers_provide_shared_block_spacing`
