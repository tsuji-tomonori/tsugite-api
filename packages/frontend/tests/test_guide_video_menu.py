"""動画の入口と、閲覧を許可された再生位置の選択を検証する。"""

from test_required_guide import PortalModule


def test_guide_video_entries_and_position(portal_module: PortalModule) -> None:
    """対象役割の入口だけを示し、画面別では動画ごとの初出位置、手順別ではその開始位置を選ぶ。"""
    videos = portal_module("content.guide_videos")
    assert videos.eligible({}, "04")
    assert not videos.eligible({"owners": ["self"]}, "09")
    assert not videos.eligible({"admin": True}, "provider")
    assert not videos.eligible({"targets": {"demo": {}}}, "17")
    user = {"admin": True, "targets": {"demo": {}}, "leads": ["team"], "auditor": True}
    assert all(videos.eligible(user, name) for name in videos.TITLES)
    assert not videos.eligible({**user, "auditor": False}, "all")
    assert videos.CHAPTERS["apply-3"] == "04"
    assert videos.CHAPTERS["review-1"] == "09"
    assert videos.CHAPTERS["member-3"] == "17"
    cues = [
        {"step": "review-start", "route": "home", "start_ms": 0},
        {"step": "review-1", "route": "inbox", "start_ms": 5000},
        {"step": "review-2", "route": "inbox", "start_ms": 9000},
    ]
    review = {"edition": "09", "cues": cues}
    flow = {"edition": "19", "cues": [{"step": "flow-editor", "route": "inbox", "start_ms": 0}]}
    through = {"edition": "provider", "cues": cues}
    movies = [review, flow, through]
    assert videos.matches(movies, "", "", "inbox") == [(review, 5000), (flow, 0)]
    assert videos.matches(movies, "09", "review-2", "") == [(review, 9000)], "[guide-position]"
    assert videos.matches(movies, "provider", "", "") == [(through, 0)]
    assert not videos.matches(movies, "19", "review-2", "")
    assert not videos.matches(movies, "17", "", "")
