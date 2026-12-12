"""画面基準の台帳が登録画面の増減を検出するか確かめる。"""

from pathlib import Path

import pytest

from tests.support.screen_baseline import (
    PHASES,
    ROOT,
    registered_login_states,
    registered_routes,
    require_registry,
    screen_cases,
)


def test_registry_detects_route_changes(tmp_path: Path) -> None:
    """登録実ファイルのコピーで画面追加と削除を一つずつ検出する。"""
    expected = set(screen_cases("asset", "product", "log", "person"))
    actual = registered_routes()
    require_registry(actual, expected)
    require_registry(registered_login_states(), set(PHASES))
    root = Path("packages/frontend/src/web_app/pages")
    for source in (ROOT / root).rglob("*.py"):
        destination = tmp_path / source.relative_to(ROOT)
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_bytes(source.read_bytes())
    home = tmp_path / root / "discover/home.py"
    original = home.read_text(encoding="utf-8")
    home.write_text("SCREENS = ()\n", encoding="utf-8")
    with pytest.raises(AssertionError, match=r"廃止=\['home'\]"):
        require_registry(registered_routes(tmp_path), expected)
    extra = original[original.index("SCREENS =") :].replace("SCREENS = (", "SCREENS += (", 1)
    extra = extra.replace('        "home",', '        "unregistered-mutant",')
    assert extra.count('"unregistered-mutant"') == 1
    home.write_text(original + "\n" + extra, encoding="utf-8")
    with pytest.raises(AssertionError, match=r"未試験=\['unregistered-mutant'\]"):
        require_registry(registered_routes(tmp_path), expected)
