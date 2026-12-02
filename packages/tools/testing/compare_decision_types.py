"""判定モデルと型注釈付きの最小コードを変異させ、型検査の検出能力を比較する。"""

import argparse
import json
import re
import subprocess
from pathlib import Path
from tempfile import TemporaryDirectory

PROJECT = "packages/model/decision-model"
SOURCE = Path("packages/model/src/decision.py")
CASES = {
    "path": ('MODEL_DIR / "model.onnx"', "MODEL_DIR / 1"),
    "tokenizer_argument": ("max_length=192", 'max_length="192"'),
    "encoding_attribute": ("item.attention_mask", "item.attention_masks"),
    "tokenizer_attribute": ("tokenizer.encode_batch(texts)", "tokenizer.encode_batches(texts)"),
    "cache_argument": ("last=False", 'last="oldest"'),
    "session_attribute": ("ort.SessionOptions()", "ort.SessionOptionsMissing()"),
    "optional": (
        "return session, tokenizer",
        "return session, tokenizer if MODEL_DIR.exists() else None",
    ),
    "return_type": ("def load():", "def load() -> str:"),
}
TOKENIZER_CASES = ("tokenizer_argument", "encoding_attribute", "tokenizer_attribute")
PROBE = """from typing import assert_type
from tokenizers import Encoding, Tokenizer


def probe(path: str, texts: list[str]) -> list[list[int]]:
    tokenizer = Tokenizer.from_file(path)
    assert_type(tokenizer, Tokenizer)
    tokenizer.enable_truncation(max_length=192)
    content = tokenizer.encode_batch(texts)
    assert_type(content, list[Encoding])
    return [item.attention_mask for item in content]
"""
DECISION_RUN = ["uv", "run", "--locked", "--project", PROJECT, "--group", "type-comparison"]
RUNTIME = """from importlib.metadata import version
from pathlib import Path
from tempfile import TemporaryDirectory
from tokenizers import Encoding, Tokenizer, models

assert version("tokenizers") == "0.22.2", "型スタブと依存版を再照合してください"
with TemporaryDirectory() as directory:
    path = str(Path(directory) / "tokenizer.json")
    Tokenizer(models.WordLevel({"hello": 0, "[UNK]": 1}, unk_token="[UNK]")).save(path)
    tokenizer = Tokenizer.from_file(path)
    assert isinstance(tokenizer, Tokenizer)
    assert tokenizer.enable_truncation(max_length=192) is None
    assert tokenizer.enable_padding(pad_id=3, pad_token="[PAD]") is None
    result = tokenizer.encode_batch(["hello"])
    assert isinstance(result, list) and isinstance(result[0], Encoding)
    assert all(isinstance(value, int) for value in result[0].ids)
    assert all(isinstance(value, int) for value in result[0].attention_mask)
    try:
        tokenizer.enable_truncation(max_length="192")
    except TypeError:
        pass
    else:
        raise AssertionError("文字列の最大長が受理されました")
    assert not hasattr(tokenizer, "encode_batches")
    assert not hasattr(result[0], "attention_masks")
"""


def mutate(source: str, target: Path, name: str) -> int:
    old, new = CASES[name]
    if source.count(old) != 1:
        raise ValueError(f"{name} の置換箇所を特定できません: {old}")
    target.write_text(source.replace(old, new), encoding="utf-8")
    return source[: source.index(old)].count("\n") + 1


def commands(directory: Path, upstream: bool) -> dict[str, list[str]]:
    project = Path(PROJECT).resolve()
    interpreter = subprocess.check_output(
        [*DECISION_RUN, "python", "-c", "import sys; print(sys.executable)"], text=True
    ).strip()
    pyright_config = PROJECT
    ty_config: list[str] = []
    mypy_config = str(project / "pyproject.toml")
    if upstream:
        # 同じ仮想環境・検索パスを使い、ローカルスタブだけを外す。
        extra = [str((project / path).resolve()) for path in ("../src", "../../backend/src/app/core")]
        empty = directory / "empty"
        empty.mkdir()
        pyright_file = directory / "pyrightconfig.json"
        pyright_file.write_text(
            json.dumps(
                {
                    "pythonVersion": "3.14",
                    "venvPath": str(project),
                    "venv": ".venv",
                    "extraPaths": extra,
                    "stubPath": str(empty),
                    "reportMissingImports": "error",
                }
            ),
            encoding="utf-8",
        )
        pyright_config = str(pyright_file)
        ty_file = directory / "ty.toml"
        ty_file.write_text(
            '[environment]\npython-version = "3.14"\n'
            f"python = {json.dumps(str(project / '.venv'))}\n"
            f"extra-paths = {json.dumps(extra)}\n",
            encoding="utf-8",
        )
        ty_config = ["--config-file", str(ty_file)]
        mypy_file = directory / "mypy.ini"
        mypy_file.write_text(
            "[mypy]\npython_version = 3.14\ncheck_untyped_defs = True\n"
            "follow_imports = silent\nfollow_untyped_imports = True\n"
            f"mypy_path = {','.join(extra)}\n",
            encoding="utf-8",
        )
        mypy_config = str(mypy_file)
    return {
        "Pyright": ["pyright", "--project", pyright_config, "--outputjson"],
        "ty": [
            *DECISION_RUN,
            "ty",
            "check",
            "--project",
            PROJECT,
            *ty_config,
            "--output-format",
            "gitlab",
        ],
        "mypy": [
            "mypy",
            "--config-file",
            mypy_config,
            "--python-executable",
            interpreter,
            "--no-incremental",
            "--no-error-summary",
            "--no-pretty",
            "--no-color-output",
            "--show-error-codes",
        ],
    }


def diagnostics(
    checker: str, command: list[str], paths: list[Path]
) -> dict[Path, list[tuple[int, str]]]:
    run = subprocess.run([*command, *paths], stdout=subprocess.PIPE, text=True, timeout=180)
    if run.returncode not in (0, 1):
        run.check_returncode()
    reports: dict[Path, list[tuple[int, str]]] = {path.resolve(): [] for path in paths}
    if checker == "Pyright":
        result = json.loads(run.stdout)
        if result["summary"]["filesAnalyzed"] != len(paths):
            raise RuntimeError("Pyrightの検査対象数が一致しません")
        for item in result["generalDiagnostics"]:
            reports[Path(item["file"]).resolve()].append(
                (item["range"]["start"]["line"] + 1, f"{item.get('rule', '')}: {item['message']}")
            )
    elif checker == "ty":
        for item in json.loads(run.stdout):
            location = item["location"]
            reports[Path(location["path"]).resolve()].append(
                (location["positions"]["begin"]["line"], f"{item['check_name']}: {item['description']}")
            )
    else:
        for row in run.stdout.splitlines():
            match = re.match(r"^(.+?):(\d+): error: (.+)$", row)
            if match:
                reports[Path(match[1]).resolve()].append((int(match[2]), match[3]))
            elif row and ": note:" not in row:
                raise RuntimeError(f"mypyの未解析出力: {row}")
    if run.returncode and not any(reports.values()):
        raise RuntimeError(f"{checker} の検査環境を確認してください")
    return reports


def relevant(checker: str, name: str, messages: list[tuple[int, str]], lines: set[int]) -> bool:
    # 検査環境のエラーや別の行の診断は変異の検出に数えない。
    rules: dict[str, dict[str, tuple[str, ...]]] = {
        "Pyright": {
            "path": ("reportOperatorIssue",),
            "tokenizer_argument": ("reportArgumentType",),
            "encoding_attribute": ("reportAttributeAccessIssue",),
            "tokenizer_attribute": ("reportAttributeAccessIssue",),
            "cache_argument": ("reportArgumentType",),
            "session_attribute": ("reportAttributeAccessIssue",),
            "optional": ("reportOptionalMemberAccess",),
            "return_type": ("reportReturnType",),
        },
        "ty": {
            "path": ("unsupported-operator",),
            "tokenizer_argument": ("invalid-argument-type", "no-matching-overload"),
            "encoding_attribute": ("missing-attribute",),
            "tokenizer_attribute": ("missing-attribute",),
            "cache_argument": ("invalid-argument-type", "no-matching-overload"),
            "session_attribute": ("missing-attribute",),
            "optional": ("missing-attribute", "possibly-missing-attribute"),
            "return_type": ("invalid-explicit-return",),
        },
        "mypy": {
            "path": ("[operator]",),
            "tokenizer_argument": ("[arg-type]",),
            "encoding_attribute": ("[attr-defined]",),
            "tokenizer_attribute": ("[attr-defined]",),
            "cache_argument": ("[arg-type]",),
            "session_attribute": ("[attr-defined]",),
            "optional": ("[union-attr]",),
            "return_type": ("[return-value]",),
        },
    }
    return any(
        line in lines
        and (message.split()[-1] if checker == "mypy" else message.partition(":")[0])
        in rules[checker][name]
        for line, message in messages
    )


def compare(require_detection: bool = False, upstream: bool = False) -> None:
    source = SOURCE.read_text(encoding="utf-8")
    failures = []
    with TemporaryDirectory() as temporary:
        directory = Path(temporary).resolve()
        paths = [SOURCE.resolve()]
        cases: dict[Path, tuple[str, set[int]]] = {}
        for name in CASES:
            path = directory / f"{name}.py"
            line = mutate(source, path, name)
            lines = {line}
            if name == "optional":
                lines.add(source[: source.index("tokenizer.encode_batch(texts)")].count("\n") + 1)
            if name == "return_type":
                lines.add(source[: source.index("return session, tokenizer")].count("\n") + 1)
            cases[path] = (name, lines)
            paths.append(path)
        probe = directory / "probe.py"
        probe.write_text(PROBE, encoding="utf-8")
        paths.append(probe)
        for name in TOKENIZER_CASES:
            path = directory / f"probe_{name}.py"
            cases[path] = (name, {mutate(PROBE, path, name)})
            paths.append(path)
        if require_detection:
            subprocess.run([*DECISION_RUN, "python", "-c", RUNTIME], check=True, timeout=60)
        for checker, command in commands(directory, upstream).items():
            reports = diagnostics(checker, command, paths)
            print(f"{checker} ({'配布元スタブ' if upstream else '補完スタブ'})")
            if reports[probe] or (checker != "mypy" and reports[SOURCE.resolve()]):
                failures.append(f"{checker}: 正常コードに診断があります")
            actual: set[str] = set()
            probes: set[str] = set()
            for path, messages in reports.items():
                print(f"  {path.stem}: {messages or '診断なし'}")
                if path not in cases:
                    continue
                name, lines = cases[path]
                detected = relevant(checker, name, messages, lines)
                print(f"    対象診断: {'検出' if detected else '未検出'}")
                is_probe = path.name.startswith("probe_")
                if detected:
                    (probes if is_probe else actual).add(name)
                # tyとmypyは未注釈のload()とcacheを越える型伝播に制約がある。
                required = (
                    is_probe
                    or checker == "Pyright"
                    or name not in {"encoding_attribute", "tokenizer_attribute", "optional"}
                )
                if required and not detected:
                    failures.append(f"{checker}: {path.stem} の対象診断なし")
            print(
                f"  検出件数: 実コード {len(actual)}/{len(CASES)}、最小コード {len(probes)}/{len(TOKENIZER_CASES)}"
            )
    if require_detection and failures:
        raise RuntimeError("\n".join(failures))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--require-detection", action="store_true")
    parser.add_argument("--upstream", action="store_true")
    args = parser.parse_args()
    if args.require_detection and args.upstream:
        parser.error("--require-detection と --upstream は同時に指定できません")
    compare(args.require_detection, args.upstream)
