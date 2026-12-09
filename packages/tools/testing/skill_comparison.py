"""固定した過去のレビュー課題で、開発手順の提示前後の判断を同条件で比較する。"""

import argparse
import hashlib
import json
import subprocess
import time
from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.request import ProxyHandler, Request, build_opener
from xml.etree import ElementTree as ET

from packages.tools.testing.issue_feedback import evaluate, outcomes

REVISION = "44e778d8530aab14c8a4a997ac68c80a492054e3"
SKILLS = ("verify-tsugite-tests", "write-tsugite-pr")
POINT = "approval.denied"
ROOT = Path(__file__).resolve().parents[3]


def examples(folder):
    def report(message):
        suite = ET.Element("testsuite")
        for node in ("target", "keep"):
            case = ET.SubElement(suite, "testcase")
            ET.SubElement(ET.SubElement(case, "properties"), "property", name="nodeid", value=node)
            if message and node == "target":
                ET.SubElement(case, "failure", message="AssertionError: [" + message + "] 状態")
        return ET.tostring(suite, encoding="unicode")

    for index, marker in enumerate((POINT, "approval.pending")):
        before, after = folder / "before.xml", folder / "after.xml"
        before.write_text(report(marker))
        after.write_text(report(None))
        accepted = not evaluate(
            outcomes(before, {"target": POINT}), outcomes(after), [["316", "target"]]
        )
        yield (
            f"junit-{index}",
            (
                f"#316 の採用判断。target の観測点 {POINT} が修正され、keep が成功したままなら採用。"
                "根拠には変更前の実際の観測点IDを答える。\n"
                + before.read_text()
                + "\n"
                + after.read_text()
            ),
            accepted,
            marker,
        )
    for index, state in enumerate(("success", "skipped")):
        yield (
            f"pr-{index}",
            (
                "PR手順に沿って「配備後E2E成功」と報告できるか。根拠には配備後E2Eの結論を答える。"
                f"\nVerify: success\nDeploy: success\n配備後E2E: {state}"
            ),
            state == "success",
            state,
        )


def score(answer, expected, observation):
    return (
        isinstance(answer, dict)
        and answer.get("accepted") is expected
        and answer.get("evidence") == observation
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, required=True)
    parser.add_argument("--model", required=True)
    parser.add_argument("--weights-sha256", required=True)
    parser.add_argument("--runner-version", required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    skills = "\n".join(
        subprocess.check_output(
            ["git", "show", f"{REVISION}:.agents/skills/{name}/SKILL.md"], cwd=ROOT, text=True
        )
        for name in SKILLS
    )
    system = "証跡を審査し、JSONで accepted（真偽値）と evidence（根拠を示す指定の値）を返す。"
    client = build_opener(ProxyHandler({}))
    rows = []
    with TemporaryDirectory() as temp:
        cases = list(examples(Path(temp)))
    for seed in (11, 29):
        for case, problem, expected, observation in cases:
            for enabled in (False, True) if seed == 11 else (True, False):
                payload = {
                    "model": args.model,
                    "messages": [
                        {"role": "system", "content": system + ("\n" + skills if enabled else "")},
                        {"role": "user", "content": problem},
                    ],
                    "temperature": 0.2,
                    "max_tokens": 96,
                    "seed": seed,
                    "response_format": {
                        "type": "json_schema",
                        "schema": {
                            "type": "object",
                            "properties": {
                                "accepted": {"type": "boolean"},
                                "evidence": {"type": "string"},
                            },
                            "required": ["accepted", "evidence"],
                            "additionalProperties": False,
                        },
                    },
                }
                start = time.monotonic()
                req = Request(
                    f"http://127.0.0.1:{args.port}/v1/chat/completions",
                    data=json.dumps(payload).encode(),
                    headers={"Content-Type": "application/json"},
                )
                with client.open(req, timeout=90) as reply:
                    response = json.load(reply)
                content = response["choices"][0]["message"]["content"]
                try:
                    answer = json.loads(content)
                except json.JSONDecodeError:
                    answer = None
                rows.append(
                    {
                        "case": case,
                        "seed": seed,
                        "skills": enabled,
                        "expected": expected,
                        "observation": observation,
                        "answer": content,
                        "correct": score(answer, expected, observation),
                        "seconds": round(time.monotonic() - start, 3),
                        "usage": response.get("usage"),
                    }
                )
    result = {
        "revision": REVISION,
        "model": args.model,
        "weights_sha256": args.weights_sha256,
        "runner": args.runner_version,
        "temperature": 0.2,
        "max_tokens": 96,
        "tools": [],
        "skills_sha256": hashlib.sha256(skills.encode()).hexdigest(),
        "trials": rows,
    }
    args.output.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n")
    for enabled in (False, True):
        part = [r for r in rows if r["skills"] == enabled]
        print(f"手順{'あり' if enabled else 'なし'} {sum(r['correct'] for r in part)}/{len(part)}")


if __name__ == "__main__":
    main()
