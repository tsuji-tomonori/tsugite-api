"""商品説明の描画と一覧への抜粋を検証する。"""

from collections.abc import Callable
from types import ModuleType

from test_components import render


def test_description_uses_text_nodes(portal_module: Callable[[str], ModuleType]) -> None:
    """表のヘッダーと強調を構造化し、入力中のHTMLとリンクを実行可能な要素に変換しない。"""
    component = portal_module("components.product_description")
    source = "## 在庫\n\n| 倉庫 | 状態 |\n|---|---|\n| 東 | **出荷可** |\n\n<b>文字</b> [参照](https://example.org)"
    _, dom = render(component.product_description, source)
    assert dom.getElementsByTagName("h2")[0].firstChild.data == "在庫"
    assert dom.getElementsByTagName("thead")[0].firstChild.tagName == "tr"
    assert dom.getElementsByTagName("th")[0].getAttribute("scope") == "col"
    assert dom.getElementsByTagName("strong")[0].firstChild.data == "出荷可"
    assert not dom.getElementsByTagName("b") and not dom.getElementsByTagName("a")
    assert "&lt;b&gt;" in dom.toxml()
    assert component.description_excerpt("これは**在庫**です。") == "これは在庫です。"
    assert component.description_excerpt("棚" * 121) == "棚" * 119 + "…"
