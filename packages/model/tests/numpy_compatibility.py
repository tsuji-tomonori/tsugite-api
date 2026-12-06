"""同じ日本語検索を二つのNumPy環境で実行し、実モデルの数値とキャッシュを照合する。"""

import json
import math
import os
import subprocess
import sys
import tomllib
from hashlib import sha256
from importlib import import_module
from importlib.metadata import version
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import call, patch

from chat_retrieval import dot, semantic

from packages.tools.packaging.build_chat import MODELS, ROOT, download

PROJECT = ROOT / "packages/model/decision-model"
QUERIES = ("倉庫の在庫数を知りたい", "商品ごとの在庫照会")
DOCUMENTS = [
    ("stock", "在庫照会。商品番号を指定して、倉庫ごとの在庫数量と引当可能数を取得します。"),
    ("shipment", "配送中の注文について、追跡番号から配達予定日を調べます。"),
    ("invoice", "請求書を発行する"),
    ("audit", "監査ログからAPIの実行履歴を確認する手順"),
]
TOLERANCE = 1e-6


def snapshot(directory):
    worker = import_module("decision")
    with patch.object(worker, "MODEL_DIR", directory):
        session, tokenizer = worker.load()
    texts = ["検索クエリ: " + q for q in QUERIES] + ["検索文書: " + text for _, text in DOCUMENTS]
    tokens = tokenizer.encode_batch(texts)
    assert any(0 in item.attention_mask for item in tokens), "パディングを含む入力が必要"
    run = session.run
    expected = []

    def observe(*args):
        outputs = run(*args)
        for row, item in zip(outputs[0].tolist(), tokens, strict=True):
            if outputs[0].ndim == 3:
                active = [token for token, keep in zip(row, item.attention_mask, strict=True) if keep]
                row = [math.fsum(column) / len(active) for column in zip(*active, strict=True)]
            norm = math.hypot(*row)
            expected.append([value / norm for value in row])
        return outputs

    with patch.object(session, "run", side_effect=observe):
        batch = worker.encode(texts)
    vectors = batch.tolist()
    assert batch.dtype.name == "float32"
    assert batch.ndim == 2 and batch.shape[0] == len(texts) and batch.shape[1] > 0
    for row, reference in zip(vectors, expected, strict=True):
        assert abs(math.hypot(*row) - 1) <= TOLERANCE
        assert all(abs(x - y) <= TOLERANCE for x, y in zip(row, reference, strict=True))

    def model(role, payload):
        return {"vectors": worker.encode_cached(payload["texts"])}

    with patch.object(worker, "encode", wraps=worker.encode) as infer:
        ranks = semantic(*QUERIES, DOCUMENTS, model)
        assert infer.call_args_list == [call(texts[:2]), call(texts[2:])]
        cached = [worker.vectors[text] for text in texts]
        repeated = worker.encode_cached([texts[-1], texts[0], texts[-1]])
        assert repeated == [cached[-1], cached[0], cached[-1]]
        assert semantic(*QUERIES, DOCUMENTS, model) == ranks and infer.call_count == 2
        new = "納期が過ぎた注文を調べる"
        mixed = worker.encode_cached([texts[0], new, new])
        assert mixed[0] == cached[0] and mixed[1] == mixed[2]
        assert infer.call_args_list[2:] == [call([new])]
    worker.vectors.clear()
    keys = [f"在庫番号{i}" for i in range(512)]
    for start in range(0, len(keys), 24):
        worker.encode_cached(keys[start : start + 24])
    with patch.object(worker, "encode", wraps=worker.encode) as eviction:
        worker.encode_cached([keys[0]])
        worker.encode_cached([new])
        assert len(worker.vectors) == 512 and keys[0] in worker.vectors and keys[1] not in worker.vectors
        restored = worker.encode_cached([keys[0], keys[1]])
        assert eviction.call_args_list == [call([new]), call([keys[1]])]
    assert all(ranks), "元の質問と言い換えの両方に候補が必要"
    assert [row[0] for row in ranks] == ["stock", "stock"], ranks
    scores = [[dot(q, d) for d in cached[2:]] for q in cached[:2]]
    return {
        "numpy": version("numpy"),
        "vectors": vectors + cached + mixed + restored,
        "eviction_misses": [c.args[0] for c in eviction.call_args_list],
        "scores": scores,
        "ranks": ranks,
        "cache_calls": [c.args[0] for c in infer.call_args_list],
    }


def compare(old, new):
    pairs = list(zip(old["vectors"], new["vectors"], strict=True))
    max_abs = max(abs(x - y) for a, b in pairs for x, y in zip(a, b, strict=True))
    min_cos = min(dot(a, b) / (math.hypot(*a) * math.hypot(*b)) for a, b in pairs)
    score_delta = max(
        abs(x - y)
        for a, b in zip(old["scores"], new["scores"], strict=True)
        for x, y in zip(a, b, strict=True)
    )
    report = {
        "baseline": old["numpy"],
        "candidate": new["numpy"],
        "max_abs": max_abs,
        "min_cosine": min_cos,
        "max_score_delta": score_delta,
        "queries": QUERIES,
        "documents": [key for key, _ in DOCUMENTS],
        "dimensions": len(pairs[0][0]),
        "baseline_scores": old["scores"],
        "candidate_scores": new["scores"],
        "baseline_ranks": old["ranks"],
        "candidate_ranks": new["ranks"],
        "baseline_cache_batches": old["cache_calls"],
        "candidate_cache_batches": new["cache_calls"],
        "baseline_eviction_misses": old["eviction_misses"],
        "candidate_eviction_misses": new["eviction_misses"],
    }
    print(json.dumps(report, ensure_ascii=False, indent=2), flush=True)
    assert max_abs <= TOLERANCE and min_cos >= 1 - TOLERANCE and score_delta <= TOLERANCE
    assert old["ranks"] == new["ranks"] and old["cache_calls"] == new["cache_calls"]
    assert old["eviction_misses"] == new["eviction_misses"]
    return report


def quality(python, directory):
    """本番の検索処理へ固定した判定モデルを接続し、候補順と参照した手順を照合する。"""
    from types import SimpleNamespace

    from app.core.chat_search import ask

    from packages.frontend.src.web_app.content.guide_content import GUIDES

    actor = SimpleNamespace(owners=set(), leads=set(), admin=False)
    documents = [
        *DOCUMENTS,
        ("shipping-cost", "配送運賃の見積もり。荷物の重量と届け先から配送料を計算します。"),
    ]
    assets = [
        SimpleNamespace(
            id=key,
            name=content.partition("。")[0],
            summary=content,
            owner="team",
            spec=json.dumps({"info": {"title": key}, "paths": {}}),
        )
        for key, content in documents
    ]
    cases = (
        ("在庫のAPIを探して", "catalog", "stock"),
        ("棚卸のAPIを探して", "catalog", "stock"),
        ("配送中の注文を追跡するAPIを探して", "catalog", "shipment"),
        ("月面探査車の走行距離のAPIを探して", "empty", None),
        ("APIキーを発行する手順を教えて", "manual", "credential"),
    )
    manifest = json.loads((MODELS / "manifest.json").read_text())["decision"]
    report = {
        "requirement": "REQ-033",
        "criteria": ["AC-01", "AC-04"],
        "commit": subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip(),
        "decision": manifest,
        "documents": [key for key, _ in documents],
        "input_sha256": sha256(json.dumps([documents, cases], ensure_ascii=False).encode()).hexdigest(),
        "cases": [],
    }
    for question, kind, expected in cases:
        batches = []

        def model(role, payload):
            if role != "decision":
                return {}
            batches.append(tuple(payload["texts"]))
            encoded = subprocess.run(
                [python, __file__, "--embed", str(directory)],
                input=json.dumps(payload),
                text=True,
                capture_output=True,
                check=True,
            )
            return {"vectors": json.loads(encoded.stdout)}

        result = ask(question, lambda: assets, actor, model)
        keys = result.get("keys", [])
        observed = {
            "question": question,
            "kind": result["kind"],
            "keys": keys,
            "expected": expected,
            "focus": result.get("focus"),
            "decision_batches": len(batches),
        }
        print(json.dumps(observed, ensure_ascii=False), flush=True)
        assert batches and any(batch[0].startswith("トピック:") for batch in batches), observed
        if expected is None:
            assert result["kind"] in {"empty", "outside"} and not keys, observed
        else:
            assert result["kind"] == kind and keys[0] == expected, observed
            assert any(len(batch) >= 4 and batch[0].startswith("検索文書:") for batch in batches), (
                observed
            )
            if kind == "catalog":
                assert keys == [expected], observed
            else:
                guide = next(item for item in GUIDES if item.id == expected)
                assert result["focus"] == [expected, 0] and guide.start == "keys", observed
                observed["step"] = guide.steps[0]
        report["cases"].append(observed)
    target = ROOT / "artifacts/decision-search-quality.json"
    target.parent.mkdir(exist_ok=True)
    target.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    if commit := os.environ.get("EVIDENCE_COMMIT"):
        page = ROOT / "evidence/items/REQ-033.md"
        body = page.read_text(encoding="utf-8")
        if commit != report["commit"] or f"対象コミット　`{commit}`" not in body.splitlines():
            raise ValueError("REQ-033の要件証跡と実モデルの対象コミットが一致しません")
        lines = [
            "## AC-01・AC-04の実モデル検証",
            "",
            "配備用の判定モデルを使用し、生成とツール選択は既定応答に固定した。",
            f"比較した商品　{', '.join(report['documents'])}",
            f"入力のSHA-256　`{report['input_sha256']}`",
            "",
            "| 質問 | 期待する先頭候補 | 取得した候補（順位順） | 引用した手順 | 推論バッチ数 |",
            "| --- | --- | --- | --- | ---: |",
        ]
        for row in report["cases"]:
            lines.append(
                f"| {row['question']} | {row['expected'] or '該当なし'} | "
                f"{', '.join(row['keys']) or '該当なし'} | {row.get('step', '対象外')} | "
                f"{row['decision_batches']} |"
            )
        lines.extend(["", "| 配布物 | リビジョン | SHA-256 |", "| --- | --- | --- |"])
        for item in manifest:
            lines.append(f"| {item['name']} | `{item['revision']}` | `{item['sha256']}` |")
        page.write_text(body.rstrip() + "\n\n" + "\n".join(lines) + "\n", encoding="utf-8")


def numpy_version(lock):
    return next(p["version"] for p in tomllib.loads(lock)["package"] if p["name"] == "numpy")


def verify(base, directory):
    lock = PROJECT / "uv.lock"
    previous = subprocess.check_output(["git", "show", f"{base}:{lock.relative_to(ROOT)}"], text=True)
    current = numpy_version(lock.read_text())
    baseline = numpy_version(previous)
    if baseline == current:
        baseline = "2.4.0"
    for item in json.loads((MODELS / "manifest.json").read_text())["decision"]:
        download(item, directory / item["name"])

    venv = directory / "venv"
    env = {**os.environ, "UV_PROJECT_ENVIRONMENT": str(venv)}
    subprocess.run(
        ["uv", "sync", "--project", str(PROJECT), "--python", "3.14", "--locked", "--no-dev"],
        env=env,
        check=True,
    )
    python = str(venv / "bin/python")

    def measure(label, required):
        target = directory / f"{label}.json"
        subprocess.run([python, __file__, "--snapshot", str(directory), str(target)], check=True)
        result = json.loads(target.read_text())
        assert result["numpy"] == required, (result["numpy"], required)
        return result

    candidate = measure("candidate", current)
    subprocess.run(
        [
            "uv",
            "run",
            "--locked",
            "--all-packages",
            "python",
            __file__,
            "--quality",
            python,
            str(directory),
        ],
        check=True,
    )
    subprocess.run(
        ["uv", "pip", "install", "--python", python, "--no-deps", f"numpy=={baseline}"], check=True
    )
    report = compare(measure("baseline", baseline), candidate)
    path = ROOT / "artifacts/decision-numpy.json"
    path.parent.mkdir(exist_ok=True)
    path.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n")


if __name__ == "__main__":
    if sys.argv[1] == "--embed":
        worker = import_module("decision")
        with patch.object(worker, "MODEL_DIR", Path(sys.argv[2])):
            print(json.dumps(worker.encode_cached(json.load(sys.stdin)["texts"]), allow_nan=False))
    elif sys.argv[1] == "--quality":
        quality(sys.argv[2], Path(sys.argv[3]))
    elif sys.argv[1] == "--snapshot":
        Path(sys.argv[3]).write_text(json.dumps(snapshot(Path(sys.argv[2])), allow_nan=False))
    else:
        with TemporaryDirectory() as folder:
            verify(sys.argv[1], Path(folder))
