"""登録済みの編集画面を既存データで開き、利用者が入力する必須項目を照合する。"""

from collections.abc import Callable
from types import ModuleType, SimpleNamespace
from typing import Any, cast


def editor_view(module: Callable[[str], ModuleType], path: str) -> Callable[[], Any]:
    """実際のルート解決と画面部品を通して編集対象のDOMを得る。"""
    ui = module("runtime.portal_ui")
    ui.window.location = SimpleNamespace(hash="#/" + path)
    units = [{"id": k, "kind": k, "name": k} for k in ("department", "project", "region")]
    ui.ctx.update(
        me={"owners": ["supply", "sales"], "targets": {}, "admin": True, "subject": "person"},
        config={"demo": False},
        policy_directory={"units": []},
        member_profile={"email": "", "full_name": "山田", "display_name": "", "revision": 1},
        workspace={
            "units": units,
            "admin": True,
            "metadata_fields": [
                {"key": k, "label": k, "builtin": k != "region", "public_values": False}
                for k in ("department", "region")
            ],
            "memberships": [{"subject": "person", "unit_id": u["id"]} for u in units],
            "users": [],
        },
        detail={
            "name": "在庫",
            "slug": "" if path == "edit/legacy" else "stock",
            "bindings": {"production": "sample" if path == "edit/legacy" else "https://example.org"},
        },
    )
    screen = module("routing.screen_registry").resolve(path)
    assert screen is not None, path
    return cast(Callable[[], Any], screen.view)
