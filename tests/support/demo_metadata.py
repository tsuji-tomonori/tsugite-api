"""隔離デモの検査済み画像を操作の前後で結び、素材や入力値を持たない確認用の目録を作る。"""

import math
import re
from collections.abc import Iterable
from dataclasses import dataclass, field
from uuid import UUID, uuid4

from packages.frontend.src.web_app.content.guide_content import BY_ID

INVALID = "デモの操作と画像の対応を確認できません"
ROLES = {
    "利用者": "consumer",
    "提供者": "provider",
    "管理者": "admin",
    "リーダー": "leader",
    "監査担当": "auditor",
    "ログイン前": "preauth",
}
STEPS = {
    f"{guide.id}-{i}": ROLES[guide.role]
    for guide in BY_ID.values()
    for i in range(1, len(guide.walkthrough) + 1)
}
ACTIONS = ("click", "input", "select", "keyboard")
MAX_INTEGER = 2**53 - 1  # ブラウザーの Number で整数の画素位置を復元できる上限。
type Size = tuple[int, int]
type Rect = tuple[float, float, float, float]


@dataclass(frozen=True, slots=True)
class DemoRun:
    """撮影元の確定コミットと合成の役割に結び付けた、撮影ごとに独立した識別子。"""

    commit: str
    role: str
    run_id: UUID = field(default_factory=uuid4, init=False)

    def __post_init__(self) -> None:
        if type(self.commit) is not str or not re.fullmatch("[0-9a-f]{40}", self.commit):
            raise ValueError(INVALID)
        if type(self.role) is not str or self.role not in ROLES.values():
            raise ValueError(INVALID)


def _size(size: Size) -> bool:
    return (
        type(size) is tuple
        and len(size) == 2
        and all(type(n) is int and 0 < n <= MAX_INTEGER for n in size)
    )


def _visible(rect: Rect | None, viewport: Size) -> Rect | None:
    """スクロール後の getBoundingClientRect の x, y, width, height を表示領域内に切り詰める。"""
    if rect is None:
        return None
    if type(rect) is not tuple or len(rect) != 4:
        raise ValueError(INVALID)
    if not all(type(n) in (int, float) and -MAX_INTEGER <= n <= MAX_INTEGER for n in rect):
        raise ValueError(INVALID)
    x, y, width, height = rect
    if width <= 0 or height <= 0:
        raise ValueError(INVALID)
    left, top = max(0, x), max(0, y)
    right, bottom = min(viewport[0], x + width), min(viewport[1], y + height)
    if right <= left or bottom <= top:
        return None
    return left, top, right - left, bottom - top


@dataclass(frozen=True, slots=True)
class DemoFrame:
    """検査済みの静止画番号と、その画像を撮った表示領域で測り直した対象。対象消失時は None。"""

    run: DemoRun
    number: int
    viewport: Size
    pixels: Size
    target: Rect | None
    at_us: int
    live: Rect | None
    sha256: str

    def __post_init__(self) -> None:
        if (
            type(self.run) is not DemoRun
            or type(self.number) is not int
            or not 1 <= self.number <= MAX_INTEGER
        ):
            raise ValueError(INVALID)
        if type(self.at_us) is not int or not 0 <= self.at_us <= MAX_INTEGER:
            raise ValueError(INVALID)
        if type(self.sha256) is not str or not re.fullmatch("[0-9a-f]{64}", self.sha256):
            raise ValueError(INVALID)
        if not _size(self.viewport) or not _size(self.pixels):
            raise ValueError(INVALID)

    def metadata(self) -> dict:
        """字幕を合成する前の画像寸法から倍率を求め、対象の外側へ丸める。"""
        box = _visible(self.target, self.viewport)
        marker = None
        if box:
            x, y, width, height = box
            sx, sy = self.pixels[0] / self.viewport[0], self.pixels[1] / self.viewport[1]
            left, top = math.floor(x * sx), math.floor(y * sy)
            right = min(self.pixels[0], math.ceil((x + width) * sx))
            bottom = min(self.pixels[1], math.ceil((y + height) * sy))
            marker = (left, top, right - left, bottom - top)
        return {
            "image": f"{self.run.run_id.hex}/demo-media/{self.number}.png",
            "at_us": self.at_us,
            "sha256": self.sha256,
            "source_css": _visible(self.live, self.viewport),
            "viewport": self.viewport,
            "pixels": self.pixels,
            "target_css": box,
            "target_px": marker,
            "highlight": marker is not None,
        }


@dataclass(frozen=True, slots=True)
class DemoStep:
    """一操作の確認結果。入力内容、キー名、セレクタ、URL、任意のファイル名は受け取らない。"""

    step_id: str
    action: str
    before: DemoFrame
    after: DemoFrame
    passed: bool

    def __post_init__(self) -> None:
        if type(self.step_id) is not str or type(self.action) is not str or self.action not in ACTIONS:
            raise ValueError(INVALID)
        if type(self.before) is not DemoFrame or type(self.after) is not DemoFrame:
            raise ValueError(INVALID)
        if type(self.passed) is not bool or STEPS.get(self.step_id) != self.before.run.role:
            raise ValueError(INVALID)
        if self.before.run != self.after.run or self.after.number != self.before.number + 1:
            raise ValueError(INVALID)
        if (
            self.before.at_us >= self.after.at_us
            or _visible(self.before.live, self.before.viewport) is None
        ):
            raise ValueError(INVALID)
        if _visible(self.before.target, self.before.viewport) is None:
            raise ValueError(INVALID)
        if _visible(self.after.target, self.after.viewport) and not _visible(
            self.after.live, self.after.viewport
        ):
            raise ValueError(INVALID)


def manifest(run: DemoRun | None, steps: Iterable[DemoStep]) -> dict | None:
    """無効時は素材を要求せず、全操作の検査に成功した一実行だけを目録にする。"""
    if run is None:
        return None
    if type(run) is not DemoRun:
        raise ValueError(INVALID)
    rows = []
    for index, step in enumerate(steps):
        if type(step) is not DemoStep or step.before.run != run or not step.passed:
            raise ValueError(INVALID)
        if index and step.before.at_us <= rows[-1]["after"]["at_us"]:
            raise ValueError(INVALID)
        if step.before.number != 2 * index + 1:
            raise ValueError(INVALID)
        rows.append(
            {
                "step_id": step.step_id,
                "action": step.action,
                "before": step.before.metadata(),
                "after": step.after.metadata(),
                "passed": step.passed,
            }
        )
    if not rows:
        raise ValueError(INVALID)
    return {
        "schema": 1,
        "run_id": run.run_id.hex,
        "commit": run.commit,
        "role": run.role,
        "steps": rows,
    }


@dataclass(frozen=True, slots=True)
class SeriesClip:
    """合成の申請を扱った一編の候補。認証、入力文、URL、応答本文は受け取らない。"""

    run: DemoRun
    entry: str
    steps: tuple[DemoStep, ...]
    request_id: UUID
    asset_id: UUID
    asset_revision: int
    environment: str
    project: str
    generation: int
    state: str
    trace_id: UUID | None = None


# 提供者は既存の「届いた申請」の記事を使う。タスク詳細のE2Eとは別の導線。
SERIES = (
    ("submit", "apply", (1, 2, 3, 4, 5), "pending"),
    ("approve", "review", (1, 2), "approved"),
    ("invoke", "invoke", (1, 2, 3, 4), "approved"),
)


def series_plan(submitted: SeriesClip, approved: SeriesClip, invoked: SeriesClip) -> dict:
    """申請の観測と各編のschema=1目録を結び、撮影許可とは独立に混在を拒否する。"""
    clips = (submitted, approved, invoked)
    first = submitted
    if (
        len({clip.run.run_id for clip in clips}) != len(SERIES)
        or first.environment != "sandbox"
        or first.project != "finance"
        or any(type(clip.generation) is not int or clip.generation < 1 for clip in clips)
        or invocations_inconsistent(first, approved, invoked)
    ):
        raise ValueError(INVALID)
    result = []
    for clip, (chapter, guide, numbers, state) in zip(clips, SERIES, strict=True):
        canonical = BY_ID[guide]
        if (
            type(clip.request_id) is not UUID
            or type(clip.asset_id) is not UUID
            or type(clip.asset_revision) is not int
            or clip.asset_revision < 1
            or clip.run.commit != first.run.commit
            or clip.run.role != ROLES[canonical.role]
            or clip.entry != canonical.start
            or clip.state != state
            or series_scope(clip) != series_scope(first)
            or tuple(step.step_id for step in clip.steps) != tuple(f"{guide}-{n}" for n in numbers)
        ):
            raise ValueError(INVALID)
        recorded = manifest(clip.run, clip.steps)
        assert recorded is not None
        result.append({"chapter": chapter, "guide": guide, "entry": clip.entry, "clip": recorded})
    return {"series_schema": 1, "commit": first.run.commit, "chapters": result}


def series_scope(clip: SeriesClip) -> tuple[UUID, UUID, int, str, str]:
    """申請識別子、掲載APIの識別子・更新版、提供環境・対象を同じ単位で比較する。"""
    return clip.request_id, clip.asset_id, clip.asset_revision, clip.environment, clip.project


def invocations_inconsistent(submitted: SeriesClip, approved: SeriesClip, invoked: SeriesClip) -> bool:
    """承認でだけ申請世代を進め、実行の照合IDは申請IDと分ける。"""
    return (
        approved.generation != submitted.generation + 1
        or invoked.generation != approved.generation
        or submitted.trace_id is not None
        or approved.trace_id is not None
        or type(invoked.trace_id) is not UUID
        or invoked.trace_id == submitted.request_id
    )
