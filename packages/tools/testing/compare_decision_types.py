"""判定モデルの一時コピーに型ミスを入れ、Pyrightとtyが報告した診断を並べる。"""

import json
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


def compare() -> None:
    source = SOURCE.read_text(encoding="utf-8")
    with TemporaryDirectory() as directory:
        paths = [SOURCE]
        for name, (old, new) in CASES.items():
            if source.count(old) != 1:
                raise ValueError(f"{name} の置換箇所を特定できません: {old}")
            path = Path(directory) / f"{name}.py"
            path.write_text(source.replace(old, new), encoding="utf-8")
            paths.append(path)

        commands = {
            "Pyright": ["pyright", "--project", PROJECT, "--outputjson"],
            "ty": [
                "uv",
                "run",
                "--locked",
                "--project",
                PROJECT,
                "--group",
                "type-comparison",
                "ty",
                "check",
                "--project",
                PROJECT,
                "--output-format",
                "gitlab",
            ],
        }
        for checker, command in commands.items():
            run = subprocess.run([*command, *paths], stdout=subprocess.PIPE, text=True)
            if run.returncode not in (0, 1):
                run.check_returncode()
            result = json.loads(run.stdout)
            reports: dict[Path, list[str]] = {path.resolve(): [] for path in paths}
            if checker == "Pyright":
                if result["summary"]["filesAnalyzed"] != len(paths):
                    raise RuntimeError("Pyrightの検査対象数が一致しません")
                for item in result["generalDiagnostics"]:
                    line = item["range"]["start"]["line"] + 1
                    reports[Path(item["file"]).resolve()].append(
                        f"{line}: {item['message'].splitlines()[0]}"
                    )
            else:
                for item in result:
                    location = item["location"]
                    line = location["positions"]["begin"]["line"]
                    reports[Path(location["path"]).resolve()].append(f"{line}: {item['description']}")
            print(checker)
            for path, messages in reports.items():
                print(f"  {path.stem}: {' / '.join(messages) if messages else '診断なし'}")
            if reports[SOURCE.resolve()] or (run.returncode and not any(reports.values())):
                raise RuntimeError(f"{checker} の検査環境または元コードを確認してください")


if __name__ == "__main__":
    compare()
