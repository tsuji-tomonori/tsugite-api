"""承認済みの命題とLeanのビルド結果を照合し、公開定理ごとに依存先を再検査する。"""

import argparse
import hashlib
import json
import os
import re
import subprocess
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
HERE = Path(__file__).parent
DIRECTORY = "tests/formal/proofs"
LEAN = "d024af099ca4bf2c86f649261ebf59565dc8c622"
CHECKER = "54a532a1e33e2de95efae8f24f4523df697e6880"
BATTERIES = "32dc18cde3684679f3c003de608743b57498c56f"
CLAIMS = {
    "lastAdmin": ("AdminSafety", "REQ-066/AC-01/administrators.handoverTest"),
    "noForward": ("ForwardSafety", "REQ-027/AC-01/grants.handoffTest"),
    "onlyOnce": ("ReviewSafety", "REQ-047/AC-02/grants.reapplyTest"),
}
EXAMPLE = {"witnesses": ("ExamplesHold", "具体例")}
AXIOMS = {"propext", "Classical.choice", "Quot.sound"}


def git(*args, cwd=ROOT):
    return subprocess.check_output(["git", *args], text=True, cwd=cwd)


def digest(text):
    return hashlib.sha256(text.encode()).hexdigest()


def approve(reference, candidate, prior, proof, updated, reason):
    """基準の更新は命題・対象要件を示した別の変更で扱う。初回は具体例だけを認める。"""
    if not reference:
        if proof is not None:
            raise ValueError("初回の命題固定と証明の同時提出")
        return "初回の命題固定"
    if prior is not None and not proof:
        raise ValueError("定理の削除")
    if reference == candidate:
        return "基準一致"
    if prior != proof:
        raise ValueError("命題と証明の同時変更")
    for name, (_, claim) in CLAIMS.items():
        condition = claim.rsplit("/", 1)[0]
        if condition.split("/")[0] not in updated or not re.search(
            rf"^命題更新：{condition} {name} \S.+$", reason, re.M
        ):
            raise ValueError(f"命題更新の要件差分と理由が必要です {condition} {name}")
    return "別PRで命題更新"


def sources(base):
    """比較元のコミットから命題と既存証明を読む。ファイル欠落とGitの失敗は区別する。"""
    paths = git("ls-tree", "-r", "--name-only", base, DIRECTORY).splitlines()

    def previous(name):
        path = f"{DIRECTORY}/{name}"
        return git("show", f"{base}:{path}") if path in paths else None

    def read(name):
        return (HERE / name).read_text()

    fixed = ("Contracts.lean", "Examples.lean")
    reference = {name: previous(name) for name in fixed if f"{DIRECTORY}/{name}" in paths}
    candidate = {name: read(name) for name in fixed}
    proof = read("Theorems.lean") if (HERE / "Theorems.lean").exists() else None
    updated = set()
    if reference and candidate != reference:
        files = git("diff", "--name-only", "-z", base, "HEAD", "--", "docs/requirements/items")
        for path in files.split("\0"):
            if (ROOT / path).is_file():
                updated.update(re.findall(r"<!-- (REQ-\d+) -->", (ROOT / path).read_text()))
    approval = approve(
        reference, candidate, previous("Theorems.lean"), proof, updated, os.getenv("PR_BODY", "")
    )
    return approval, candidate, proof


def toolchain():
    repo = Path(os.environ["LEAN4LEAN"]).resolve()
    libraries = [repo, repo / ".lake/packages/batteries"]
    for directory, expected in zip(libraries, (CHECKER, BATTERIES), strict=True):
        if git("rev-parse", "HEAD", cwd=directory).strip() != expected or git(
            "status", "--porcelain", cwd=directory
        ):
            raise ValueError("独立カーネルの依存版が異なります")
    version = subprocess.check_output(["lean", "--version"], text=True)
    if "version 4.30.0," not in version or LEAN not in version:
        raise ValueError("Leanの版が異なります")
    return [str(directory / ".lake/build/lib/lean") for directory in libraries]


def declarations(proof):
    """証明の中に入れた入出力、未完了の穴、追加の仮定を許可しない。型はビルド後にも照合する。"""
    if re.search(
        r"\b(sorry|admit|axiom|unsafe|partial|import|elab|macro|syntax|initialize|run_cmd|native_decide|opaque|postulate)\b|[#@]",
        proof,
    ):
        raise ValueError("許可していない証明コマンド")
    for name, (goal, _) in CLAIMS.items():
        if len(re.findall(rf"^theorem {name} : {goal} := by\b", proof, re.M)) != 1:
            raise ValueError(f"公開命題が異なるか定理の脱落 {name}")


def checked(goals, build, replay):
    """公理の列挙と別のカーネルでの再構成が両方そろった結果だけを返す。"""
    rows = {}
    for name, (goal, claim) in goals.items():
        matches = re.findall(
            rf"^'Tsugite\.{name}' (?:depends on axioms: \[([^\]]*)\]|does not depend on any axioms)$",
            build,
            re.M,
        )
        if len(matches) != 1:
            raise ValueError(f"公理一覧の欠落 {name}")
        axioms = set(filter(None, matches[0].split(", ")))
        if not axioms <= AXIOMS:
            raise ValueError(f"許可外の公理 {name}")
        captures = re.findall(
            rf"^verified Tsugite\.{name} Tsugite\.{goal} ([1-9]\d*) (.+)$", replay, re.M
        )
        if len(captures) != 1:
            raise ValueError(f"独立再検査の未実行または命題不一致 {name}")
        count, dependencies = captures[0]
        names = set(dependencies.split(","))
        if not {f"Tsugite.{name}", f"Tsugite.{goal}", *axioms} <= names:
            raise ValueError(f"依存先の欠落 {name}")
        rows[name] = {
            "claim": claim,
            "goal": goal,
            "axioms": sorted(axioms),
            "declarations": int(count),
            "dependencies": sorted(names),
        }
    return rows


def check_module(source, goals, libraries):
    """ビルドと再検査に別プロセスを使い、前回のoleanと探索パスを引き継がない。"""
    with tempfile.TemporaryDirectory() as temp:
        workspace = Path(temp)
        audit = (HERE / "Audit.lean").read_text()
        for name, (goal, _) in goals.items():
            source += f"\n#print axioms Tsugite.{name}\n"
            audit += f"\n#eval audit `Tsugite.{name} `Tsugite.{goal}\n"
        (workspace / "Assurance.lean").write_text(source)
        (workspace / "Audit.lean").write_text(audit)

        def execute(*cmd, extra=()):
            env = {**os.environ, "LEAN_PATH": os.pathsep.join([temp, *extra])}
            process = subprocess.run(
                cmd,
                cwd=temp,
                env=env,
                text=True,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                timeout=360,
            )
            if process.returncode:
                raise ValueError(f"{cmd[-1]} 検査失敗 {process.returncode}\n{process.stdout[-1200:]}")
            return process.stdout

        compiled = execute("lean", "-DwarningAsError=true", "-o", "Assurance.olean", "Assurance.lean")
        if "replaying Assurance" not in execute("leanchecker", "-v", "Assurance"):
            raise ValueError("ビルドの再検査記録がありません")
        replay = execute("lean", "-s", "65536", "Audit.lean", extra=libraries)
        return checked(goals, compiled, replay)


def verify(base):
    approval, fixed, proof = sources(base)
    libraries = toolchain()
    goals = EXAMPLE.copy()
    if proof is not None:
        declarations(proof)
        goals.update(CLAIMS)
    source = "\n".join([*fixed.values(), proof or ""])
    rows = check_module(source, goals, libraries)
    return {
        "commit": git("rev-parse", "HEAD").strip(),
        "base": base,
        "approval": approval,
        "lean": LEAN,
        "checker": CHECKER,
        "batteries": BATTERIES,
        "inputs": {name: digest(text) for name, text in fixed.items()},
        "proof": digest(proof) if proof is not None else None,
        "example": rows.pop("witnesses"),
        "theorems": rows,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--base", required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    evidence = verify(args.base)
    args.output.parent.mkdir(exist_ok=True, parents=True)
    args.output.write_text(json.dumps(evidence, ensure_ascii=False, sort_keys=True) + "\n")
    print(
        evidence["approval"],
        "具体例と一般定理",
        len(evidence["theorems"]),
        "件の命題と公理を確認しました",
    )
