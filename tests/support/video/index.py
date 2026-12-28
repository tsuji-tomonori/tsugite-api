"""業務・手順・関連要件と完成映像の時刻を照合し、検索用の索引と字幕を作る。"""

import hashlib
import html
from dataclasses import dataclass
from pathlib import Path

from packages.frontend.src.web_app.content.guide_content import GUIDES
from packages.frontend.src.web_app.content.guide_workflows import ROLES, WORKFLOWS
from packages.tools.design.guide_scope import guide_conditions
from tests.support.demo_metadata import STEPS
from tests.support.ui_scenes import JOURNEYS
from tests.support.video.plan import SUBSTITUTIONS, Shot

INVALID = "業務・字幕・索引と実尺の対応が不正です"
type Cue = tuple[int, int, str]

# #430の76要件は維持しつつ、運用・配備要件のうち画面にも該当する条件を明示して扱う。
EXTRA = {"REQ-058/AC-05": "member", "REQ-091/AC-07": "credential", "REQ-091/AC-08": "metrics"}


def digest(path: Path) -> str:
    with path.open("rb") as content:
        return hashlib.file_digest(content, "sha256").hexdigest()


def timeline(shots: tuple[Shot, ...], durations: dict[str, int]) -> dict[str, list[dict]]:
    """記録順には依存せず、ガイドが指定する順序に実測時間を積算する。"""
    expected = [
        key
        for n, w in enumerate(WORKFLOWS, 1)
        if any(s.chapter == n for s in shots)
        for key, _ in w.points
    ]
    if not expected or expected != [s.key for s in shots] or set(expected) != durations.keys():
        raise ValueError(INVALID)
    result = {}
    for s in shots:
        duration = durations[s.key]
        if type(duration) is not int or duration < 4000 or duration % 100:
            raise ValueError(INVALID)
        cuts = result.setdefault(f"{s.chapter:02}", [])
        start = cuts[-1]["end_ms"] if cuts else 0
        journey = JOURNEYS[s.chapter - 1]
        scene = next((item for item in journey.scenes if item.seconds == s.seconds), None)
        cuts.append(
            {
                "id": s.key,
                "start_ms": start,
                "end_ms": start + duration,
                "text": s.text,
                "article": s.key.partition("-")[0] if s.key in STEPS else None,
                "route": s.route,
                "actor": s.role,
                "test": s.node,
                "baseline": {
                    "issue": journey.issue,
                    "seconds": s.seconds,
                    "case": scene.case,
                    "change": SUBSTITUTIONS[s.key][1] if s.key in SUBSTITUTIONS else scene.boundary,
                }
                if scene
                else None,
            }
        )
    return result


def programs(cuts: dict[str, list[dict]], full: bool) -> dict[str, list[str]]:
    """全件版は20業務と各役割・総集編を要求する。試写では未収録の業務を通し版で補わない。"""
    editions = {key: [key] for key in cuts}
    if full:
        if list(cuts) != [f"{i:02}" for i in range(1, 21)]:
            raise ValueError(INVALID)
        for role in ROLES:
            editions[role] = [key for key in cuts if WORKFLOWS[int(key) - 1].role == role]
        # 申請を追う通し版はガイドの章番号順ではなく、同じ申請の承認を経てから実行に進む。
        editions["all"] = [
            "01",
            "02",
            "03",
            "04",
            "09",
            "07",
            *(k for k in cuts if int(k) > 4 and k not in ("07", "09")),
        ]
    return editions


def timing(
    cuts: dict[str, list[dict]], selection: list[str], short: bool
) -> tuple[tuple[Cue, ...], tuple[Cue, ...]]:
    """短編では手順別、通し版では業務別にチャプターを付ける。"""
    captions = []
    chapters = []
    elapsed = 0
    for key in selection:
        start = elapsed
        for point in cuts[key]:
            stop = start + point["end_ms"]
            if start + point["start_ms"] != elapsed or stop <= elapsed:
                raise ValueError(INVALID)
            captions.append((elapsed, stop, point["text"]))
            elapsed = stop
        chapters.append((start, elapsed, key + " " + WORKFLOWS[int(key) - 1].title))
    return tuple(captions), tuple(captions if short else chapters)


@dataclass(frozen=True)
class Edition:
    """配信対象ごとの実際の編集順と、その映像に含まれる役割を記録する。"""

    keys: list[str]
    captions: tuple[Cue, ...]
    chapters: tuple[Cue, ...]
    info: dict


def editions(cuts: dict[str, list[dict]], full: bool) -> dict[str, Edition]:
    """提供者だけが見る版からは、管理者による公開審査の場面自体を除いて時刻を再計算する。"""
    result = {}
    for name, selection in programs(cuts, full).items():
        for restricted in (False, True) if name in ("12", "provider") else (False,):
            included = {key: cuts[key] for key in selection}
            if restricted:
                elapsed = 0
                included["12"] = []
                for point in cuts["12"]:
                    if point["actor"] == "admin":
                        continue
                    stop = elapsed + point["end_ms"] - point["start_ms"]
                    included["12"].append({**point, "start_ms": elapsed, "end_ms": stop})
                    elapsed = stop
            short = name in cuts
            captions, chapters = timing(included, selection, short)
            points = [point for rows in included.values() for point in rows]
            roles = {WORKFLOWS[int(k) - 1].role for k in selection}
            roles.update(p["actor"] for p in points if p["actor"] != "preauth")
            if not roles <= ROLES.keys() or (restricted and roles != {"provider"}):
                raise ValueError(INVALID)
            starts = (
                {name: 0}
                if short
                else {key: cue[0] for key, cue in zip(selection, chapters, strict=True)}
            )
            keys = [p["id"] for p in points]
            info = {
                "edition": name,
                "roles": sorted(roles),
                "starts": starts,
                "duration_ms": chapters[-1][1],
                "steps": {key: cue[0] for key, cue in zip(keys, captions, strict=True)},
            }
            filename = {"provider": "provider-only", "12": "12-provider"}[name] if restricted else name
            result[filename] = Edition(keys, captions, chapters, info)
    return result


def stamp(ms: int) -> str:
    hours, rest = divmod(ms, 3_600_000)
    minutes, rest = divmod(rest, 60_000)
    seconds, millis = divmod(rest, 1000)
    return f"{hours:02}:{minutes:02}:{seconds:02}.{millis:03}"


def vtt(cues: tuple[Cue, ...], duration: int) -> bytes:
    lines = ["WEBVTT", ""]
    last = 0
    for start, stop, text in cues:
        if start != last or stop <= start or stop > duration or not text.strip() or "\n" in text:
            raise ValueError(INVALID)
        lines.extend([f"{stamp(start)} --> {stamp(stop)}", html.escape(text), ""])
        last = stop
    if not cues or last != duration:
        raise ValueError(INVALID)
    return ("\n".join(lines) + "\n").encode()


def references(cuts: dict[str, list[dict]]) -> dict[str, dict]:
    """同じ試験の場面と参考になる記事を区別する。要件合否は既存の受入証跡だけが判定する。"""
    index = {}
    for req, ac, article, classification, cases in guide_conditions(GUIDES):
        key = f"{req.identifier}/{ac.key}"
        related = [n for n, j in enumerate(JOURNEYS, 1) if int(req.identifier[4:]) in j.requirements]
        if not article:
            index[key] = {"outside": classification}
            continue
        if (not related and EXTRA.get(key) != article) or not cases or classification != "条件別":
            raise ValueError(f"{key} の業務・追試が未分類です")
        links = []
        for number, points in cuts.items():
            if int(number) not in related and not any(p["article"] == article for p in points):
                continue
            direct = [p for p in points if p["test"].partition("[")[0] in cases or p["test"] in cases]
            examples = [p for p in points if p["article"] == article]
            match = "同じ業務試験" if direct else "関連記事" if examples else "関連業務"
            for point in direct or examples or points[:1]:
                links.append(
                    {
                        "clip": number,
                        "step": point["id"],
                        "start_ms": point["start_ms"],
                        "relation": match,
                    }
                )
        if not links and len(cuts) == len(WORKFLOWS):
            raise ValueError(f"{key} に対応する映像がありません")
        index[key] = {"article": article, "tests": cases, "links": links}
    return index
