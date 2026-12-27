"""最後の管理者を識別する式を変更せず取り出し、固定したPython変換器で採否を判定する。"""

import argparse
import ast
import json
import subprocess
from pathlib import Path
from tempfile import TemporaryDirectory
from time import monotonic

from tests.formal.proofs.verify import CLAIMS, LEAN, ROOT, digest

REVISION = "a9855841611852b50c570ee90a2f27e60556946c"
BASE = f"https://raw.githubusercontent.com/facebookresearch/code-proof/{REVISION}/skills/code-proof/semantics/"
FRONTEND = "Languages/Python/Frontend/"
FILES = {
    "Core/Frontend/lean_module.py": "19c3a8a3a2a93e912b2ddb59f43e4af7c731295b77fb1f98f9e9bfa9567e874f",
    FRONTEND + "FEATURES.md": "0e5ede17e792d4296b56be7a458edfcab015b18f06765f9dfc8b5164d5d37637",
    FRONTEND + "py2lhl.py": "ee3ed7e94ae37a1c0a48cbb19f81fd380b06f3c94d4c40777a387c277a14b290",
    "Languages/Python/oracle.toml": "2871502d426cbeeec394eb28a2e60536b24cb944ba57f42d3cbe012d87f95497",
}
SOURCE = "packages/backend/src/app/apis/organization/admin_roles.py"
SAVED = ROOT / "docs/examples/last-admin-translation.json"
REJECTION = "REJECT line 2: set displays (Set)"


def extract(source):
    """副作用を含むルート全体から、409を返す直前の式の原文だけを抽出する。"""
    (function,) = (
        node
        for node in ast.parse(source).body
        if isinstance(node, ast.FunctionDef) and node.name == "update_admin_role"
    )
    (guard,) = (
        node
        for node in ast.walk(function)
        if isinstance(node, ast.If)
        and len(node.body) == 1
        and isinstance(node.body[0], ast.Raise)
        and isinstance(node.body[0].exc, ast.Call)
        and ast.unparse(node.body[0].exc.args[0]) == "409"
    )
    expression = ast.get_source_segment(source, guard.test)
    if expression != "admins == {subject}":
        raise ValueError("対象の式または対応構文の再評価が必要です")
    return f"def is_last(admins, subject):\n    return {expression}\n"


def identity(source):
    guard = extract(source)
    return {
        "claim": CLAIMS["lastAdmin"][1],
        "source": SOURCE,
        "source_sha256": digest(source),
        "function": "update_admin_role",
        "caller": "PUT /api/members/{subject}/admin-role",
        "guard": guard,
        "guard_sha256": digest(guard),
        "converter": REVISION,
        "files": FILES,
        "cpython": "3.12.16",
        "lean": LEAN,
    }


def validate(data, source):
    """変換器の異常終了、対象変更と受理結果の取り違えを拒否する。"""
    if data["identity"] != identity(source):
        raise ValueError("古い変換結果")
    if (data["exit"], data["reason"], data["first"], data["theorems"], data["differential"]) != (
        3,
        REJECTION,
        "Set",
        0,
        0,
    ):
        raise ValueError("変換拒否の根拠が不一致")
    if not data["seconds"] > 0 or data["decision"] != "見送り":
        raise ValueError("未評価")


def prepare(temp, local):
    for name, sha in FILES.items():
        output = temp / name
        output.parent.mkdir(exist_ok=True, parents=True)
        if local:
            output.write_bytes((local / name).read_bytes())
        else:
            subprocess.run(
                ["curl", "-fsS", "--retry", "3", BASE + name, "-o", str(output)], check=True, timeout=120
            )
        if digest(output.read_text()) != sha:
            raise ValueError(f"変換器と仕様の固定版が異なります {name}")
    features = (temp / FRONTEND / "FEATURES.md").read_text()
    if (
        "| `Compare` | modelled | one operator only" not in features
        or "| `Set` | rejected | set displays" not in features
    ):
        raise ValueError("構文の分類変更")


def evaluate(local, python):
    source = (ROOT / SOURCE).read_text()
    scope = identity(source)
    if LEAN not in subprocess.check_output(["lean", "--version"], text=True):
        raise ValueError("Leanの版が異なります")
    with TemporaryDirectory() as directory:
        tmp = Path(directory)
        prepare(tmp, local)
        (tmp / "predicate.py").write_text(scope["guard"])
        args = [python, "-I", "-B", FRONTEND + "py2lhl.py", "--src", "predicate.py"]

        def convert(*options):
            return subprocess.run(
                [*args, *options],
                cwd=tmp,
                env={"HOME": directory, "LC_ALL": "C.UTF-8"},
                text=True,
                capture_output=True,
                timeout=30,
            )

        start = monotonic()
        actual = convert("--module", "LastAdmin")
        elapsed = monotonic() - start
        detail = convert("--report-all", "--json")
        report = json.loads(detail.stdout)
        if (
            detail.returncode != 3
            or report["translates"]
            or actual.stdout
            or not report["interpreter"]["is_pinned"]
            or report["interpreter"]["running"] != scope["cpython"]
        ):
            raise ValueError("構文の拒否と変換実行が一致しません")
        first = report["functions"][0]["rejections"][0]
        evidence = {
            "identity": scope,
            "exit": actual.returncode,
            "reason": actual.stderr.strip(),
            "first": first["construct"],
            "seconds": round(elapsed, 6),
            "theorems": 0,
            "differential": 0,
            "decision": "見送り",
            "domain": "確定済みの有効管理者を表す空でない文字列集合と、そこに属する解除対象。本人が唯一なら409、他の管理者がいれば解除できる。",
            "coverage": "Compare は単一比較に対応。Set は未対応。実装から抽出した式に引数とreturnを補い、集合や比較を置換しない。認証、DB、HTTP例外は抽出範囲外。",
            "limit": "変換が拒否されたためLeanモジュールは未生成。値・例外の差分試験なし。変換器の正しさと変換後の定理は未証明。",
            "cost": "セット型・等価比較の意味論と差分試験を追加するか、所属確認済みの要素数に判定を分離し同値性を検査する必要がある。専用CPythonと4ファイルの版管理を伴うため、本番変更と全PRでの実行は見送る。",
        }
        validate(evidence, source)
        return evidence


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--local", type=Path)
    parser.add_argument("--python", type=Path)
    parser.add_argument("--save", action="store_true")
    options = parser.parse_args()
    interpreter = options.python or Path(
        subprocess.check_output(["uv", "python", "find", "--no-project", "3.12.16"], text=True).strip()
    )
    result = evaluate(options.local, interpreter.resolve())
    text = json.dumps(result, ensure_ascii=False, indent=2) + "\n"
    if options.save:
        SAVED.write_text(text)
    else:
        validate(json.loads(SAVED.read_text()), (ROOT / SOURCE).read_text())
    print(text, end="")
