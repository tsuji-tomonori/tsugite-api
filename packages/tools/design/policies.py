"""受入条件の識別子、複数段落の本文と検証先を読み取る。"""

import re
from collections.abc import Iterator
from dataclasses import dataclass
from typing import Literal


@dataclass(frozen=True)
class Observation:
    method: Literal["Quint", "実装検証"]
    targets: tuple[str, ...]
    expected: str

    def __post_init__(self):
        if self.method not in ("Quint", "実装検証") or not self.targets or not self.expected.strip():
            raise ValueError(
                "観測点には検証先と期待結果が必要です。実装検証の区分と理由を確認してください"
            )


@dataclass(frozen=True)
class Policy:
    key: str
    text: str
    observations: tuple[Observation, ...]

    def render(self) -> str:
        lines = [f"> {obs.method} {' '.join(obs.targets)} — {obs.expected}" for obs in self.observations]
        return f"<!-- {self.key} -->\n{self.text}\n\n" + "\n".join(lines)


def policies(body: str) -> Iterator[Policy]:
    section = body.partition("## 決めた方針\n")[2].partition("### 受入テスト")[0]
    key = ""
    lines: list[str] = []
    evidence: list[Observation] = []
    seen = set()

    def finish() -> Policy:
        text = "\n".join(lines).strip()
        if not text or not evidence:
            raise ValueError(f"{key or text}: 受入条件の本文と検証先が必要です")
        return Policy(key, text, tuple(evidence))

    for line in section.splitlines():
        marker = re.fullmatch(r"<!-- (AC-[0-9]{2,}) -->", line)
        if marker:
            if lines or evidence or key:
                yield finish()
            key = marker[1]
            if key in seen:
                raise ValueError(f"{key}: 受入条件の識別子が重複しています")
            seen.add(key)
            lines, evidence = [], []
        elif line.startswith("> "):
            prefix, sep, expected = line[2:].partition(" — ")
            method, *targets = prefix.split()
            if not sep or method not in ("Quint", "実装検証"):
                raise ValueError(f"{key}: 検証先と期待結果の形式が不正です")
            evidence.append(
                Observation("Quint" if method == "Quint" else "実装検証", tuple(targets), expected)
            )
        elif line.strip():
            if evidence:
                yield finish()
                key, lines, evidence = "", [], []
            lines.append(line)
        elif lines and not evidence:
            lines.append("")
    if lines or evidence or key:
        yield finish()
