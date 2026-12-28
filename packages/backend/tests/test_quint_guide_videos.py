"""ログイン中の役割の組合せと、実際に取得可能な操作動画を照合する。"""

from types import SimpleNamespace

import pytest
from app.apis.discover import guide_videos
from app.core.auth import Actor

from tests.support.quint import histories
from tests.support.video.index import editions, timeline
from tests.support.video.plan import program


@pytest.mark.parametrize("states", histories("guidevideos"))
def test_permitted_guide_editions(states, monkeypatch):
    """兼務の追加と解除を再生し、専用版、審査担当者を含む映像、全編の境界を照合する。"""
    monkeypatch.setattr(
        guide_videos, "workspace_targets", lambda db: {"stock": SimpleNamespace(owner="supply")}
    )
    shots = program()
    versions = editions(timeline(shots, {s.key: 4000 for s in shots}), True)
    data = {"videos": {name: video.info for name, video in versions.items()}}
    for state in states:
        roles = set(state["duties"]["#set"])
        projects = frozenset({"supply"} if "provider" in roles else {"finance"})
        viewer = Actor(
            "viewer",
            projects,
            projects,
            "auditor" in roles,
            False,
            admin="admin" in roles,
            leads=frozenset({"dept"}) if "leader" in roles else frozenset(),
        )
        permitted = guide_videos.visible(None, viewer, data)
        actual = {
            filename
            for name, filename in permitted.items()
            if name in {"04", "09", "12", "15", "16", "17", "all"}
        }
        assert actual == set(state["files"]["#set"]), "[guide-edition] 閲覧可能な役割が異なります"
        if "provider" in roles:
            assert permitted["provider"] == ("provider" if "admin" in roles else "provider-only")
        else:
            assert "provider" not in permitted
