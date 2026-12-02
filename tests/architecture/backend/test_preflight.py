"""公開前の試行と本処理が共有する判定、試行経由の書き込みを検査する。"""

from packages.tools.design.effects import SourceIndex


def test_previews_use_read_only_decisions():
    """試行から到達するSQL・AWS操作を読み取りに制限し、実操作と同じ判定を必須にする。"""
    index = SourceIndex()
    for preview, live, shared in (
        ("register.preview_change", "register.edit", "app.core.change_preview.edit_scope"),
        ("flow_trial.trial_review_flow", "publish.publish", "app.core.review_flow.initial_state"),
        ("flow_trial.trial_review_flow", "apply.apply", "app.core.review_flow.initial_state"),
        ("flow_trial.trial_review_flow", "publish.decide_publication", "app.core.publication.assigned"),
        ("flow_trial.trial_review_flow", "decide.decide", "app.core.publication.assigned"),
    ):
        trial = index.trace(["app.apis.catalog." + preview])
        assert shared in trial.calls & index.trace(["app.apis.catalog." + live]).calls
        assert not trial.unresolved
        assert not [effect for effect in trial.effects if effect[2] != "R"]
