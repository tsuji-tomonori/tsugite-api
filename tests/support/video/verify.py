"""完成物を発行する直前に、現在のガイド・実尺・字幕・全ファイルを再照合する。"""

import json
import re
from pathlib import Path

from tests.support.video.index import INVALID, digest, programs, references, timeline, timing, vtt
from tests.support.video.media import measure
from tests.support.video.plan import program

SUFFIXES = (".mp4", ".ja.vtt", ".chapters.vtt")


def verify_files(folder: Path, files: dict, editions: set[str]) -> None:
    """未加工素材・リンク・不明なファイルの追加と、欠落・破損を拒否する。"""
    names = {key + suffix for key in editions for suffix in SUFFIXES}
    if files.keys() != names or {p.name for p in folder.iterdir()} != names | {"index.json"}:
        raise ValueError(INVALID)
    for name in sorted(names):
        p = folder / name
        if (
            p.is_symlink()
            or not p.is_file()
            or not p.stat().st_size
            or files[name] != {"bytes": p.stat().st_size, "sha256": digest(p)}
        ):
            raise ValueError(INVALID)


def verify_bundle(folder: Path, commit: str, *, full: bool = True) -> dict:
    """索引を信用せず、手順と開始位置を復元し、全編のチャプターと各字幕を照合する。"""
    catalog = folder / "index.json"
    if catalog.is_symlink() or not catalog.is_file():
        raise ValueError(INVALID)
    data = json.loads(catalog.read_bytes())
    if (
        data["schema"] != 1
        or not re.fullmatch("[a-f0-9]{40}", commit)
        or data["commit"] != commit
        or not re.fullmatch("[a-f0-9]{32}", data["run"])
        or data["full"] is not full
    ):
        raise ValueError(INVALID)
    shots = tuple(s for s in program() if full or f"{s.chapter:02}" in data["cuts"])
    durations = {
        p["id"]: p["end_ms"] - p["start_ms"] for points in data["cuts"].values() for p in points
    }
    cuts = timeline(shots, durations)
    if data["cuts"] != cuts or data["requirements"] != json.loads(json.dumps(references(cuts))):
        raise ValueError(INVALID)
    editions = programs(cuts, full)
    if data["videos"].keys() != editions.keys():
        raise ValueError(INVALID)
    verify_files(folder, data["files"], set(editions))
    for name, selection in editions.items():
        captions, chapters = timing(cuts, selection, name in cuts)
        length = measure(folder / (name + ".mp4"), chapters)
        starts = (
            {name: 0}
            if name in cuts
            else {key: cue[0] for key, cue in zip(selection, chapters, strict=True)}
        )
        if data["videos"][name] != {"duration_ms": length, "starts": starts}:
            raise ValueError(INVALID)
        for suffix, cues in ((".ja.vtt", captions), (".chapters.vtt", chapters)):
            if (folder / (name + suffix)).read_bytes() != vtt(cues, length):
                raise ValueError(INVALID)
    return data
