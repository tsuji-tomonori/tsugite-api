"""画面仕様書の掲載内容をポータルの定義と照合する。"""

from app.authorization.contract import bindings

from packages.tools.design import screens


def test_screen_specs_cover_registered_routes_and_guide_images():
    """全登録ルートの権限、親画面、認証手順、操作画像を掲載し、再生成すると同じ仕様書になる。"""
    page = screens.render()
    sections = {
        section.splitlines()[0].split("`#/")[1].removesuffix("`").removesuffix("…"): section
        for section in page.split("\n### ")[1:]
    }
    actions = bindings("screens")
    assert sections.keys() == actions.keys()
    for path, action in actions.items():
        assert f"[{action}](apis/authorization.md#{action})" in sections[path]
    assert "親画面　`#/catalog`" in sections["apply/"]
    assert "apply-3.jpg)" in sections["api/"]
    assert "apply-5.jpg)" in sections["apply/"]
    assert "初回パスワードの変更" in page.partition("\n### ")[0]
    assert {p.name for p in (screens.FRONTEND / "public/guide-screens").glob("*.jpg")} == {
        line.rsplit("/", 1)[1][:-1] for line in page.splitlines() if "/guide-screens/" in line
    }
    assert screens.DOCUMENT.read_bytes() == page.encode()
