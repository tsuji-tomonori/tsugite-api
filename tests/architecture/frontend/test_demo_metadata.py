"""合成の表示領域と操作結果から、動画用目録の座標、分離、失敗時の扱いを検証する。"""

import json
from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from uuid import UUID

import pytest

from tests.support.demo_metadata import (
    INVALID,
    DemoFrame,
    DemoRun,
    DemoStep,
    SeriesClip,
    manifest,
    series_plan,
)

SHA = "1234abcd" * 5


def sample(run: DemoRun, number: int = 1, action: str = "click") -> DemoStep:
    """入力内容を渡さず、スクロール後の狭い画面を模した前後二枚を用意する。"""
    before = DemoFrame(
        run, number, (390, 844), (780, 1688), (-3.5, 810.25, 41, 50), number * 10, (1, 1, 2, 2), "a" * 64
    )
    after = replace(before, at_us=number * 10 + 1, number=number + 1, target=(13, 9, 20, 10))
    return DemoStep("apply-1", action, before, after, True)


def test_demo_target_remeasured_per_image() -> None:
    """狭幅で見切れた対象を切り詰め、要素移動後は画像ごとの位置と表示倍率で強調する。"""
    run = DemoRun(SHA, "consumer")
    step = sample(run)
    step = replace(step, after=replace(step.after, viewport=(320, 640), pixels=(400, 800)))
    data = manifest(run, [step])
    assert data is not None
    row = json.loads(json.dumps(data))["steps"][0]
    assert row["before"]["target_css"] == [0, 810.25, 37.5, 33.75]
    assert row["before"]["target_px"] == [0, 1620, 75, 68], "[demo-frame-scale] 画像ごとの表示倍率"
    assert row["after"]["target_px"] == [16, 11, 26, 13], "[demo-frame-scale] 画像ごとの表示倍率"
    assert row["before"]["highlight"] and row["after"]["highlight"]


def test_missing_target_never_reuses_previous_coordinates() -> None:
    """前画像で対象を確認できなければ拒否し、操作後の消失や画面外への移動なら強調しない。"""
    step = sample(DemoRun(SHA, "consumer"))
    for missing in (None, (390, 2, 28, 80), (0, -60, 20, 60)):
        with pytest.raises(ValueError, match=INVALID):
            replace(step, before=replace(step.before, target=missing))
        after = replace(step, after=replace(step.after, target=missing)).after.metadata()
        assert after["target_css"] is after["target_px"] is None
        assert after["highlight"] is False


def test_demo_step_contract_has_no_free_text() -> None:
    """四種類の操作だけを記録し、入力値やキー名、自由形式の識別子と未検証の結果を拒否する。"""
    run = DemoRun(SHA, "consumer")
    actions = ["click", "input", "select", "keyboard"]
    steps = [sample(run, n * 2 + 1, action) for n, action in enumerate(actions)]
    data = manifest(run, steps)
    assert data is not None
    assert data["commit"] == SHA and data["role"] == "consumer"
    assert [row["action"] for row in data["steps"]] == actions
    for row in data["steps"]:
        assert set(row) == {"step_id", "action", "passed", "before", "after"}
        assert row["passed"] is True
        for image in (row["before"], row["after"]):
            assert set(image) == {
                "image",
                "pixels",
                "at_us",
                "sha256",
                "source_css",
                "viewport",
                "target_css",
                "target_px",
                "highlight",
            }
    dummy = "合成の未保存入力"
    for field in ("action", "step_id", "passed"):
        with pytest.raises(ValueError, match=INVALID) as caught:
            replace(steps[0], **{field: dummy})
        assert dummy not in str(caught.value)
    for field in ("input", "text", "key", "url", "token"):
        with pytest.raises(TypeError):
            replace(steps[0], **{field: dummy})
    for step_id in ("apply-0", "apply-6", "publish-1"):
        with pytest.raises(ValueError, match=INVALID):
            replace(steps[0], step_id=step_id)
    for invalid in (
        [],
        steps[1:],
        steps[::-1],
        [steps[0], steps[0]],
        [*steps[:-1], replace(steps[-1], passed=False)],
    ):
        with pytest.raises(ValueError, match=INVALID):
            manifest(run, invalid)


def test_parallel_demo_runs_are_isolated() -> None:
    """同じ版と役割でも実行単位で素材を分離し、別の撮影の前後画像や目録を混在させない。"""
    with ThreadPoolExecutor(max_workers=2) as pool:
        a, b = pool.map(DemoRun, [SHA, SHA], ["consumer", "consumer"])
    left, right = sample(a), sample(b)
    assert left.before.metadata()["image"] != right.before.metadata()["image"]
    for wrong in (right.after, sample(DemoRun("a" * 40, "consumer")).after):
        try:
            replace(left, after=wrong)
        except ValueError:
            continue
        raise AssertionError("[demo-frame-run] 別実行の画像を同じ操作に使用した")
    with pytest.raises(ValueError, match=INVALID):
        manifest(a, [right])
    with pytest.raises(ValueError, match=INVALID):
        replace(left, after=replace(left.after, number=3))


def test_demo_invalid_geometry_and_context() -> None:
    """欠損や異常な座標、画面寸法、未登録の役割とコミットを目録へ通さない。"""
    step = sample(DemoRun(SHA, "consumer"))
    for bad in (0.0, -1, float("nan"), float("inf"), True):
        with pytest.raises(ValueError, match=INVALID):
            replace(step, after=replace(step.after, target=(1, 1, bad, 10)))
    for bad in (-1, 10.5, True):
        with pytest.raises(ValueError, match=INVALID):
            replace(step.before, at_us=bad)
    with pytest.raises(ValueError, match=INVALID):
        replace(step, after=replace(step.after, at_us=step.before.at_us))
    with pytest.raises(ValueError, match=INVALID):
        replace(step.before, sha256="invalid")
    with pytest.raises(ValueError, match=INVALID):
        replace(step, before=replace(step.before, live=None))
    with pytest.raises(ValueError, match=INVALID):
        replace(step, after=replace(step.after, live=None))
    for size in ((0, 844), (390, False), (390, 844.5)):
        with pytest.raises(ValueError, match=INVALID):
            replace(step.after, viewport=size)
    with pytest.raises(ValueError, match=INVALID):
        DemoRun("main", "consumer")
    with pytest.raises(ValueError, match=INVALID):
        DemoRun(SHA, "unknown")


def test_disabled_demo_ignores_source() -> None:
    """撮影を無効にした呼び出しでは画像の収集や待機を開始しない。"""
    assert manifest(None, (sample(DemoRun("", "")) for _ in range(1))) is None


def linked_samples() -> tuple[SeriesClip, SeriesClip, SeriesClip]:
    """録画・アプリなしで照合用の合成申請と、別々の編の台本を作る。"""

    def clip(role: str, guide: str, entry: str, n: int, generation: int, state: str) -> SeriesClip:
        run = DemoRun(SHA, role)
        steps = []
        for i in range(n):
            geometry = sample(DemoRun(SHA, "consumer"), 2 * i + 1)
            steps.append(
                DemoStep(
                    f"{guide}-{i + 1}",
                    "click",
                    replace(geometry.before, run=run),
                    replace(geometry.after, run=run),
                    True,
                )
            )
        return SeriesClip(
            run,
            entry,
            tuple(steps),
            UUID(int=10),
            UUID(int=20),
            4,
            "sandbox",
            "finance",
            generation,
            state,
            UUID(int=30) if guide == "invoke" else None,
        )

    return (
        clip("consumer", "apply", "catalog", 5, 1, "pending"),
        clip("provider", "review", "inbox", 2, 2, "approved"),
        clip("consumer", "invoke", "mine", 4, 2, "approved"),
    )


def test_demo_series_links_synthetic_request() -> None:
    """申請・届いた申請での承認・実行を同じ合成申請に結び、各編の既存目録を保持する。"""
    clips = linked_samples()
    result = series_plan(*clips)
    assert [entry["chapter"] for entry in result["chapters"]] == ["submit", "approve", "invoke"]
    assert [entry["entry"] for entry in result["chapters"]] == ["catalog", "inbox", "mine"]
    assert [entry["clip"] for entry in result["chapters"]] == [
        manifest(clip.run, clip.steps) for clip in clips
    ]
    assert all(entry["clip"]["schema"] == 1 for entry in result["chapters"])
    rendered = json.dumps(result)
    for forbidden in (clips[0].request_id, clips[0].asset_id, clips[2].trace_id):
        assert str(forbidden) not in rendered


def test_demo_series_refuses_mixed_cases() -> None:
    """申請ID・商品版・環境・世代やタスク詳細など、別の対象・導線を混ぜた台本を拒否する。"""
    submitted, approved, invoked = linked_samples()
    for bad in (
        replace(approved, request_id=UUID(int=11)),
        replace(approved, asset_id=UUID(int=21)),
        replace(approved, asset_revision=5),
        replace(approved, environment="production"),
        replace(approved, generation=submitted.generation),
        replace(approved, entry="tasks"),
    ):
        with pytest.raises(ValueError, match=INVALID):
            series_plan(submitted, bad, invoked)
    with pytest.raises(ValueError, match=INVALID):
        series_plan(submitted, approved, replace(invoked, trace_id=submitted.request_id))
    with pytest.raises(ValueError, match=INVALID):
        series_plan(submitted, approved, replace(invoked, steps=invoked.steps[::-1]))
