"""撮影に利用した試験の合格・来歴・寸法・バイト列を照合し、編集に渡せる場面を決める。"""

import json
import re
import struct
from hashlib import sha256
from pathlib import Path
from xml.etree import ElementTree

from packages.tools.testing.requirement_evidence import property_values
from tests.support.demo_metadata import DemoFrame, DemoRun
from tests.support.video.plan import Shot

INVALID = "試験の合格・版・撮影対象を確認できません"


def check_frame(root: Path, shot: Shot, commit: str, row: dict) -> None:
    """表示領域と画像を別々に照合し、画面外・変更済みの強調位置を拒否する。"""
    path = root / f"{shot.key}.png"
    if not path.is_file() or path.is_symlink():
        raise ValueError(INVALID)
    image = path.read_bytes()
    if (
        len(image) < 33
        or image[:16] != b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR"
        or row["role"] != shot.role
        or row["commit"] != commit
        or row["run"] != root.name
        or row["source"] != shot.source
        or row["route"] != shot.route
        or not re.fullmatch("[a-f0-9]{32}", row["session"])
        or row["theme"] not in ("auto", "dark", "light")
        or row["kind"] not in ("click", "select", "input", "result")
        or (shot.width and row["viewport"][0] != shot.width)
        or (shot.theme and row["theme"] != shot.theme)
    ):
        raise ValueError(INVALID)
    frame = DemoFrame(
        DemoRun(commit, shot.role),
        1,
        tuple(row["viewport"]),
        struct.unpack(">II", image[16:24]),
        tuple(row["target_css"]),
        row["at_us"],
        tuple(row["source_css"]) if row["source_css"] else None,
        sha256(image).hexdigest(),
    )
    meta = frame.metadata()
    meta.pop("image")
    if not meta["highlight"] or any(row[k] != v for k, v in json.loads(json.dumps(meta)).items()):
        raise ValueError(INVALID)


def verified(root: Path, shots: tuple[Shot, ...], commit: str) -> dict[str, dict]:
    """名前・実行・役割が一致する一意なJUnit成功例だけを採用し、記事順で返す。"""
    expected = {s.key: s for s in shots}
    nodes = {s.node for s in shots}
    if len(shots) != len(expected) or not nodes or not re.fullmatch("[0-9a-f]{32}", root.name):
        raise ValueError(INVALID)
    seen = {}
    sessions = {}
    for report in root.glob("part*.xml"):
        for case in ElementTree.parse(report).iter("testcase"):
            names = property_values(case, "nodeid")
            if (
                len(names) != 1
                or names[0] not in nodes
                or property_values(case, "source_commit") != [commit]
                or any(case.find(status) is not None for status in ("failure", "error", "skipped"))
            ):
                raise ValueError(INVALID)
            node = names[0]
            nodes.remove(node)
            for value in property_values(case, "video_shot"):
                row = json.loads(value)
                key = row["key"]
                if (
                    key not in expected
                    or key in seen
                    or expected[key].node != node
                    or sessions.setdefault((node, row["role"]), row["session"]) != row["session"]
                ):
                    raise ValueError(INVALID)
                check_frame(root, expected[key], commit, row)
                seen[key] = row
    if nodes or seen.keys() != expected.keys() or len(set(sessions.values())) != len(sessions):
        raise ValueError(INVALID)
    return {key: seen[key] for key in expected}
