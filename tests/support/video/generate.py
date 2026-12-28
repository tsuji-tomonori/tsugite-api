"""隔離した合格済みE2Eから操作ガイドの短編・通し版・時刻索引を一括で生成する。"""

import argparse
import json
import os
import re
import subprocess
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from tempfile import TemporaryDirectory
from time import monotonic
from uuid import uuid4

from tests.support.portal_server import ROOT
from tests.support.screenshots import source_sha
from tests.support.video.capture import safe_text
from tests.support.video.collect import collect
from tests.support.video.evidence import verified
from tests.support.video.index import digest, programs, references, timeline, timing, vtt
from tests.support.video.layout import plates
from tests.support.video.media import animate, assemble
from tests.support.video.plan import Shot, program
from tests.support.video.verify import verify_bundle


def render(
    root: Path, output: Path, shots: tuple[Shot, ...], commit: str, jobs: int, full: bool
) -> dict:
    """合格した同一実行からのみ映像を編集し、短編と通し版を同じ実測時間にそろえる。"""
    rows = verified(root, shots, commit)
    if any(not safe_text(s.text) for s in shots):
        raise ValueError("字幕の検査に失敗しました")
    with ThreadPoolExecutor(jobs) as pool:
        pending = {plate.key: pool.submit(animate, root, plate) for plate in plates(root, shots, rows)}
        cuts = timeline(shots, {key: f.result() for key, f in pending.items()})
    editions = programs(cuts, full)
    index = {
        "schema": 1,
        "commit": commit,
        "run": root.name,
        "full": full,
        "cuts": cuts,
        "requirements": references(cuts),
        "videos": {},
        "files": {},
    }

    def edit(edition: str) -> tuple[str, dict]:
        selection = editions[edition]
        captions, chapters = timing(cuts, selection, edition in cuts)
        keys = [point["id"] for key in selection for point in cuts[key]]
        duration = assemble(root, output / (edition + ".mp4"), keys, chapters)
        for suffix, cues in ((".ja.vtt", captions), (".chapters.vtt", chapters)):
            (output / (edition + suffix)).write_bytes(vtt(cues, duration))
        starts = (
            {edition: 0}
            if edition in cuts
            else {key: cue[0] for key, cue in zip(selection, chapters, strict=True)}
        )
        return edition, {"duration_ms": duration, "starts": starts}

    with ThreadPoolExecutor(jobs) as pool:
        index["videos"] = dict(pool.map(edit, editions))
    index["files"] = {
        p.name: {"bytes": p.stat().st_size, "sha256": digest(p)} for p in sorted(output.iterdir())
    }
    return index


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--jobs", type=int, default=2, choices=range(1, 9))
    parser.add_argument("--name", default=uuid4().hex)
    parser.add_argument("--chapters", type=int, nargs="+", choices=range(1, 21))
    parser.add_argument("--commit")
    args = parser.parse_args()
    os.umask(0o077)
    if not re.fullmatch(r"[a-zA-Z0-9_-]{1,80}", args.name):
        parser.error("保存名に使用できない文字があります")
    dest = ROOT / "build/guide-videos" / args.name
    dest.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    if dest.exists() or dest.is_symlink() or dest.parent.resolve() != dest.parent:
        parser.error("既存の版・外部領域には書き込めません")
    commit = source_sha()
    if args.commit and args.commit != commit:
        parser.error("指定された版とチェックアウトが異なります")
    shots = tuple(s for s in program() if not args.chapters or s.chapter in args.chapters)
    started = monotonic()
    total = len({s.chapter for s in shots})
    print(f"隔離環境で{total}編・{len(shots)}場面の試験を開始", flush=True)
    with TemporaryDirectory(dir=dest.parent) as work:
        root = Path(work) / uuid4().hex
        output = Path(work) / "output"
        root.mkdir()
        output.mkdir()
        collect(root, shots, args.jobs)
        print("撮影元の全試験が合格しました。動画を編集します", flush=True)
        index = render(root, output, shots, commit, args.jobs, total == 20)
        if subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip() != commit:
            raise ValueError("生成中にチェックアウトの版が変わりました")
        index["elapsed_seconds"] = round(monotonic() - started, 2)
        (output / "index.json").write_text(
            json.dumps(index, ensure_ascii=False, separators=(",", ":")) + "\n"
        )
        verify_bundle(output, commit, full=total == 20)
        output.rename(dest)
    size = sum(p.stat().st_size for p in dest.iterdir())
    print(
        f"{dest.relative_to(ROOT)}  {len(index['videos'])}本  {index['elapsed_seconds']}秒  {size}バイト"
    )


if __name__ == "__main__":
    main()
