"""受入条件の識別子、複数段落の本文と検証先を読み取る。"""

import re
from collections.abc import Iterator
from dataclasses import dataclass


@dataclass(frozen=True)
class Policy:
    key: str
    text: str
    evidence: tuple[str, ...]


def policies(body: str) -> Iterator[Policy]:
    section = body.partition("## 決めた方針\n")[2].partition("### 受入テスト")[0]
    key = ""
    lines: list[str] = []
    evidence: list[str] = []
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
            evidence.append(line)
        elif line.strip():
            if evidence:
                yield finish()
                key, lines, evidence = "", [], []
            lines.append(line)
        elif lines and not evidence:
            lines.append("")
    if lines or evidence or key:
        yield finish()
