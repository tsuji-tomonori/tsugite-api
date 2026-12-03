"""公開前の試行と本処理が共有する判定、試行経由の書き込みを検査する。"""

from packages.tools.design.effects import SourceIndex


def test_previews_use_read_only_decisions():
    """試行から到達するSQL・AWS操作を読み取りに制限し、実操作と同じ判定を必須にする。"""
    index = SourceIndex()
    for preview, live, shared in (
        (
            "provider.register.preview_change",
            "provider.register.edit",
            "app.core.change_preview.edit_scope",
        ),
        (
            "provider.flow_trial.trial_review_flow",
            "provider.publish.publish",
            "app.core.review_flow.initial_state",
        ),
        (
            "provider.flow_trial.trial_review_flow",
            "discover.apply.apply",
            "app.core.review_flow.initial_state",
        ),
        (
            "provider.flow_trial.trial_review_flow",
            "provider.publish.decide_publication",
            "app.core.publication.assigned",
        ),
        (
            "provider.flow_trial.trial_review_flow",
            "provider.decide.decide",
            "app.core.publication.assigned",
        ),
    ):
        trial = index.trace(["app.apis." + preview])
        assert shared in trial.calls & index.trace(["app.apis." + live]).calls
        assert not trial.unresolved
        assert not [effect for effect in trial.effects if effect[2] != "R"]
