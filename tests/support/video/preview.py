"""PRの変更ファイルから再撮影する業務を選ぶ。共有部や不明な影響は全件を再検査する。"""

import os
import subprocess
from collections import defaultdict
from pathlib import Path

from tests.support.screen_baseline import ROOT, route_sources
from tests.support.ui_scenes import JOURNEYS
from tests.support.video.plan import program

ALL = frozenset(range(1, len(JOURNEYS) + 1))
HANDOFF = {4, 9, 7}


def affected(files: set[str]) -> set[int]:
    """実画面の登録場所、撮影元テストと業務台帳を結ぶ。申請・承認・実行は常に合わせて確認する。"""
    if not files:
        return set(ALL)
    sources = route_sources()
    shared = {sources.get(path) for path in ("home", "guide", "guide/")}
    chapters: dict[str, set[int]] = defaultdict(set)
    for n, journey in enumerate(JOURNEYS, 1):
        for route in journey.routes:
            if route in sources:
                chapters[sources[route]].add(n)
    for shot in program():
        chapters[shot.node.partition("::")[0]].add(shot.chapter)
        if shot.route in sources:
            chapters[sources[shot.route]].add(shot.chapter)
    selected: set[int] = set()
    for path in files:
        if path == "README.md" or path.startswith(("docs/generated/", "docs/dev-rules/")):
            continue
        if path in shared or path not in chapters or not (ROOT / path).is_file():
            return set(ALL)
        selected.update(chapters[path])
    if selected & HANDOFF:
        selected.update(HANDOFF)
    return selected


def main() -> None:
    base = os.getenv("BASE_SHA")
    selected = set(ALL)
    if base:
        diff = subprocess.run(
            ["git", "diff", "--name-only", "--no-renames", "-z", f"{base}...HEAD", "--"],
            stdout=subprocess.PIPE,
            cwd=ROOT,
        )
        if diff.returncode == 0:
            selected = affected({os.fsdecode(name) for name in diff.stdout.split(b"\0") if name})
    chapters = " ".join(str(n) for n in sorted(selected))
    print(f"動画の検証対象 {len(selected)}編 {chapters}")
    with Path(os.environ["GITHUB_OUTPUT"]).open("a", encoding="utf-8") as output:
        print(f"chapters={chapters}", file=output)


if __name__ == "__main__":
    main()
