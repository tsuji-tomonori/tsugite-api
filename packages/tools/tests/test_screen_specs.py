"""画面仕様書の掲載内容をポータルの定義と照合する。"""

from app.authorization.contract import bindings

from packages.frontend.src.web_app.content.guide_content import GUIDES
from packages.tools.design import screens


def test_screen_specs_cover_registered_routes_and_guide_steps():
    """全登録ルートの権限、親画面、認証手順、ガイド手順を掲載し、再生成すると同じ仕様書になる。"""
    page = screens.render()
    sections = {
        section.splitlines()[0].split("`#/")[1].removesuffix("`").removesuffix("…"): section
        for section in page.split("\n### ")[1:]
    }
    actions = bindings("screens")
    assert sections.keys() == actions.keys()
    for path, action in actions.items():
        assert "| ctx のキー |" in sections[path]
        assert f"[{action}](apis/authorization.md#{action})" in sections[path]
    assert "親画面　`#/catalog`" in sections["apply/"]
    assert "手順3（`#/guide/apply`）" in sections["api/"]
    assert "手順5（`#/guide/apply`）" in sections["apply/"]
    assert "初回パスワードの変更" in page.partition("\n### ")[0]
    for guide in GUIDES:
        for number in range(1, len(guide.walkthrough) + 1):
            assert page.count(f"{guide.title}・手順{number}（`#/guide/{guide.id}`）") == 1
    assert screens.DOCUMENT.read_bytes() == page.encode()


def test_screen_state_sources_and_components():
    """検索入力と検索結果、並列取得した本人情報と所属の対応を、それぞれの描画部品まで照合する。"""
    tables = screens.state_tables()

    def row(page, key):
        return next(line for line in tables[page] if f"| `{key}` |" in line)

    assert "入力 search" in row("catalog", "query")
    assert "URL location.hash.q" in row("catalog", "query")
    assert "apis.products.catalog().items" in row("catalog", "rows")
    assert "components.catalog.catalog_results" in row("catalog", "rows")
    assert "apis.products.catalog().total" in row("catalog", "total")
    assert "状態 size" not in row("catalog", "query")
    assert "apis.organization.profile()" in row("profile", "member_profile")
    assert "apis.organization.workspace()" not in row("profile", "member_profile")
    assert "apis.organization.workspace()" in row("profile", "profile_directory")
    assert "components.profile.person_metadata" in row("profile", "profile_directory")
    assert "apis.session.me()" in row("profile", "me")
    assert "runtime.portal_shell.result_banner" in row("profile", "message")
    assert "apis.products.catalog()" not in str(tables["profile"])
    assert "入力 chat-question" in row("home", "chat")
    assert "apis.messages.wait_for_result()" in row("home", "chat")
    assert "components.chat_views.show_result" in row("home", "chat")
    assert "log_chat" not in row("home", "chat")
    assert "URL location.hash.q" not in str(tables["profile"])
