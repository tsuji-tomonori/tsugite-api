"""実行した検査式から要件・実装・SQL・移行版を双方向に引ける検証証跡を作る。"""

import argparse
import io
import json
import os
import re
import subprocess
import sys
import tarfile
import tomllib
from collections import Counter, defaultdict
from pathlib import Path
from tempfile import TemporaryDirectory
from xml.etree import ElementTree

from packages.tools.design.formal_changes import git
from packages.tools.design.obligation_inventory import current_inventory
from packages.tools.design.obligation_trace import CLAIMS
from packages.tools.design.requirement_model import REQUIREMENTS
from packages.tools.testing.mutations import MUTATIONS
from packages.tools.testing.requirement_evidence import (
    AWS,
    assertion_rows,
    catalog,
    node_anchor,
    property_values,
)
from tests.formal.proofs import report as proof_report
from tests.formal.proofs.verify import CLAIMS as THEOREMS
from tests.recovery import interleaving_evidence, release_evidence
from tests.support import migration_report, obligation_scope
from tests.support.decision_report import publish_decisions
from tests.support.defect_report import link_defects, publish_defects


def denominator(scope):
    """内容が削られた場合は別の追加で件数を補っても変更元を検出する。"""
    entries = {}
    for name in (
        "requirements",
        "conditions",
        "claims",
        "models",
        "operations",
        "tables",
        "revisions",
        "tests",
    ):
        values = list(scope[name])
        if not values or len(set(values)) != len(values):
            raise ValueError(f"{name}: 母集合が空または重複しています")
        entries[name] = set(values)
    entries["effects"] = {
        f"{name} {effect}"
        for name, record in scope["operations"].items()
        for effect in record.get("sql", ())
    }
    entries["constraints"] = {
        f"{table}.{kind} {json.dumps(column, sort_keys=True)}"
        for table, data in scope["tables"].items()
        for kind, keys in data.items()
        for column in keys
    }
    return entries


def compare(before, after, body=""):
    """PRで明示された廃止だけを許容し、理由を証跡に残す。"""
    retired = {}
    old, current = denominator(before), denominator(after)
    for kind in old:
        for key in sorted(old[kind] - current[kind]):
            identity = f"{kind}/{key}"
            reason = re.search(r"^検証対象廃止：" + re.escape(identity) + r"[ 　]+(\S.*)$", body, re.M)
            if not reason:
                raise ValueError(f"{identity}: 分母が縮小しました。廃止対象と理由を明記してください")
            retired[identity] = reason[1]
    for node, count in before["assertions"].items():
        if node in after["assertions"] and after["assertions"][node] < count:
            reason = re.search(r"^検査式変更：" + re.escape(node) + r"[ 　]+(\S.*)$", body, re.M)
            if not reason or not after["assertions"][node]:
                raise ValueError(f"{node}: 検査式が減少しました")
            retired[f"assertions/{node}"] = reason[1]
    return retired


def baseline(base):
    """比較元のFastAPIとpytestを展開先から読み込み、PR側の登録を使い回さない。"""
    with TemporaryDirectory() as temp:
        tree = Path(temp)
        archive = subprocess.check_output(["git", "archive", base])
        with tarfile.open(fileobj=io.BytesIO(archive)) as bundle:
            bundle.extractall(tree, filter="data")
        manifest = tree / "scope.json"
        config = tomllib.loads((tree / "pyproject.toml").read_text())
        paths = config["tool"]["pytest"]["ini_options"]["pythonpath"]
        prior = tree / "tests/support/obligation_scope.py"
        subprocess.run(
            [sys.executable, str(prior) if prior.exists() else obligation_scope.__file__, str(manifest)],
            cwd=tree,
            check=True,
            env={**os.environ, "PYTHONPATH": os.pathsep.join(str(tree / p) for p in paths)},
        )
        return json.loads(manifest.read_text())


def screenshot_targets():
    """同じ受入テストを別々の画面の根拠にする指定を要件の正本から求める。"""
    config = tomllib.loads(Path("pyproject.toml").read_text())
    checks, errors = catalog(Path.cwd(), [*config["tool"]["pytest"]["ini_options"]["testpaths"], AWS])
    if errors:
        raise ValueError(errors)
    result = {}
    for req in REQUIREMENTS:
        images = defaultdict(set)
        for check in checks[Path(req.path).stem]:
            if check.shot:
                images[check.node].add(tuple([check.shot, *check.extra_shots]))
        result[req.identifier] = images
    return result


def observed_cases(source, commit, images=None):
    """公開される要件別XMLから、成功して実行された式だけを取得する。"""
    results = {}
    pages = defaultdict(set)
    for case in ElementTree.parse(source).iter("testcase"):
        (node,) = property_values(case, "nodeid")
        if not commit or property_values(case, "source_commit") != [commit]:
            raise ValueError(f"{source.stem} {node}: 実装SHAが異なります")
        required = tuple(item.attrib["name"] for item in case.findall("required-image"))
        if required in pages[node] or any(
            case.find(tag) is not None for tag in ("failure", "error", "skipped")
        ):
            raise ValueError(f"{source.stem} {node}: 結果が重複または未完了です")
        if not assertion_rows(case):
            raise ValueError(f"{source.stem} {node}: 実行した検査式がありません")
        pages[node].add(required)
        recorded = property_values(case, "assertion")
        if node in results and results[node] != recorded:
            raise ValueError(f"{source.stem} {node}: 画面ごとの検査式が不一致です")
        results[node] = recorded
    for node, groups in pages.items():
        expected = (images or {}).get(node.partition("[")[0], {()})
        if groups != expected:
            raise ValueError(
                f"{source.stem} {node}: 要件に指定した画面と観測の過不足 {groups ^ expected}"
            )
    return results


def classify(node, direct, accepted, mutations):
    base = node.partition("[")[0]
    if node in direct:
        return "受入条件の直接観測"
    if base in accepted:
        return "要件の補助試験"
    if node in mutations or base in mutations:
        return "欠陥の検出力"
    if node.startswith(("packages/tools/tests/", "tests/architecture/", "tests/formal/")):
        return "検査器・設計規則"
    if node.startswith("tests/recovery/"):
        return "障害の再生"
    if node.startswith("tests/e2e/deployed/"):
        return "配備後の確認"
    if node.startswith("packages/") and "/tests/" in node:
        return "配布単位の回帰試験"
    raise ValueError(f"役割が未分類のケース {node}")


def connect(scope, inventory, results=None):
    """主張に直接対応したノードだけを参照し、同じ表に触れる他の試験とは分離する。"""
    claims = inventory["claims"]
    if set(scope["claims"]) != claims.keys():
        raise ValueError(f"受入条件と検証義務の参照が不一致: {set(scope['claims']) ^ claims.keys()}")
    if set(scope["models"]) != {c["target"] for c in claims.values() if c["method"] == "Quint"}:
        raise ValueError("未参照の形式ケースがあります")
    tests = defaultdict(list)
    for node in scope["tests"]:
        tests[node.partition("[")[0]].append(node)
    direct = defaultdict(set)
    evidence = {}
    for key, claim in claims.items():
        req = key.partition("/")[0]
        if (
            not claim["assumptions"]
            or not all(s.strip() for s in claim["assumptions"])
            or not claim["limit"]
        ):
            raise ValueError(f"{key}: 仮定または未証明部分が不明です")
        for target in claim["tests"]:
            nodes = [target] if "[" in target else tests.get(target, [])
            if not nodes or any(node not in scope["tests"] for node in nodes):
                raise ValueError(f"{key}: 未収集の検証先 {target}")
            for node in nodes:
                direct[node].add(key)
                if results is None:
                    continue
                actual = results.get(req, {}).get(node)
                if not actual:
                    raise ValueError(f"{key}: 必須ケース未実行 {node}")
                if node in evidence and actual != evidence[node]:
                    raise ValueError(f"{key}: 同一ケースの証跡が不一致 {node}")
                evidence[node] = actual
                missing = set(claim["required_assertions"]) - {line.split("\t")[0] for line in actual}
                if missing:
                    raise ValueError(f"{key}: 必須検査式の未実行 {missing}")
    accepted = {
        line.split("`")[1]
        for r in REQUIREMENTS
        for line in r.acceptance.splitlines()
        if line.startswith("- 受入テスト ")
    }
    mutations = {m.test for m in MUTATIONS}
    roles = {n: classify(n, direct, accepted, mutations) for n in scope["tests"]}
    return direct, evidence, roles


def index_graph(scope, inventory, direct, evidence, traces, execution=None):
    """参照の種類を区別して逆引きを生成し、静的な到達候補を実行済みSQLに数えない。"""
    reverse = defaultdict(set)
    claims = inventory["claims"]
    by_function = defaultdict(set)
    for node, keys in direct.items():
        filename = node.partition("::")[0]
        reverse[node].update(keys)
        reverse[filename].update(keys)
        by_function[node.partition("[")[0]].update(keys)
        for value in evidence.get(node, ()):
            reverse["assert " + value.partition("\t")[0]].update(keys)
    for key, claim in claims.items():
        for ref in [
            key,
            claim["condition"],
            claim["source"],
            "packages/tools/design/requirement_model.py",
            claim["target"],
            *claim["layers"],
            *claim["assumptions"],
        ]:
            reverse[ref].add(key)
        if claim["method"] == "Quint":
            reverse["tests/formal/" + claim["target"].partition(".")[0] + ".qnt"].add(key)
    for mutation in MUTATIONS:
        keys = direct.get(mutation.test, by_function.get(mutation.test, set()))
        if keys:
            reverse["mutation " + mutation.name].update(keys)
            reverse[mutation.source].update(keys)
    for operation, data in scope["operations"].items():
        keys = set().union(*(by_function[node] for node in data["tests"]))
        if not keys:
            raise ValueError(f"{operation}: 登録操作から検証義務を逆引きできません")
        for ref in (
            operation,
            data.get("route", operation),
            *data.get("symbols", {}),
            *data.get("symbols", {}).values(),
        ):
            reverse[ref].update(keys)
        for effect in data.get("sql", ()):
            verb, table, function = effect.split()
            reverse[effect].update(keys)
            reverse["table " + table].update(keys)
    if execution is not None:
        for operation, report in execution["contracts"].items():
            keys = reverse[operation]
            if "sample" in report:
                sample = report["sample"]
                if "file" in sample:
                    reverse[sample["file"]].update(keys)
                for sql in sample["sql"]:
                    reverse["SQL " + sql].update(keys)
                continue
            for indexes in report["outcomes"].values():
                for number in indexes:
                    actual = execution["records"][number]
                    related = keys | direct.get(actual["test"], set())
                    reverse[f"execution {number}"].update(related)
                    for statement in actual["sql"]:
                        sql = execution["queries"][statement["id"]]
                        reverse["SQL " + sql].update(related)
                        source = statement["origin"]
                        reverse[source].update(related)
                        reverse[source.partition(":")[0]].update(related)
                    for row in actual["changes"]:
                        reverse["table " + row["table"]].update(related)
    for claim in CLAIMS:
        key = claim.identifier
        trace = traces.get(key)
        if not trace or not trace.get("sql") or not trace.get("detection"):
            raise ValueError(f"{key}: 発行SQLまたは欠陥の検出結果がありません")
        for ref in (
            "business_examples",
            "decision_coverage",
            "decision_regression",
            "decision_replay",
            "decision_space",
            "decision_witness",
            "decision_report",
        ):
            reverse[f"tests/support/{ref}.py"].add(key)
        reverse["tests/formal/compositions/authority.qnt"].add(key)
        for diff in trace.get("差分検出", {}).values():
            if "検査式" in diff:
                reverse["mutation " + diff["検査式"]].add(key)
        reverse["table " + claim.table].add(key)
        reverse["mutation " + trace["mutation"]].add(key)
        for statement in trace["sql"]:
            reverse["SQL " + statement["sql"]].add(key)
            reverse[statement["origin"]].add(key)
            reverse[statement["origin"].partition(":")[0]].add(key)
    for name, table in scope["tables"].items():
        keys = reverse["table " + name]
        # 表の全件照合を行う検査と実行中の観測は区別して表示する。
        keys.update(k for k, c in claims.items() if c["target"] == "test_migrated_tables_match_quint")
        for field in table["columns"]:
            reverse[name + "." + field].update(keys)
        for kind in ("primary", "unique", "indexes", "checks", "foreign"):
            for rule in table[kind]:
                reverse[f"{name} {kind} {rule}"].update(keys)
        reverse[f"tests/formal/tables/{name}.qnt"].update(keys)
        if name != "alembic_version":
            reverse[f"packages/database/src/tsugite_db/models/{name}.py"].update(keys)
    for version, change in scope["revisions"].items():
        keys = set().union(*(reverse["table " + table] for table in change["tables"]))
        reverse["revision " + version].update(keys)
        reverse[change["file"]].update(keys)
    for path, keys in reverse.items():
        if path.startswith(("packages/", "tests/", "docs/")) and path.endswith((".qnt", ".md", ".py")):
            if not Path(path).is_file():
                raise ValueError(f"{path}: 変更元が存在しません")
    return {k: sorted(v) for k, v in sorted(reverse.items()) if v}


def publish_operations(path, execution, reverse):
    """実行番号から機密値を持たない発行SQLと確定行を引けるようにする。"""
    (path / "operations.json").write_text(
        json.dumps(execution, ensure_ascii=False, separators=(",", ":")) + "\n"
    )
    lines = [
        "# 操作別の発行SQLと確定行",
        "",
        f"実装 `{execution['commit']}`。合成データのSQLite。外部サービスは試験用の応答。",
        "同時要求は区間全体で検査し、単独の更新実績には含めない。主キーは観測内の表別の行番号。",
        "ロールバック・同値更新・別取引を分離する。必要・許可以外の操作は禁止する。",
        "[全試行とSQLの原本](operations.json) の records を0から数え、sql の id で queries を引く。",
        "",
        "```sh",
        "uv run --locked --all-packages python -m tests.support.operation_sql /tmp/operations.json",
        "uv run --locked --all-packages python -m tests.support.operation_contract /tmp/operations.json",
        "```",
        "",
    ]
    references = defaultdict(list)
    for name, report in execution["contracts"].items():
        route = report["route"]
        conditions = sorted({k.rsplit("/", 1)[0] for k in reverse[name]})
        anchor = "op-" + str(len(lines))
        lines += [f'<a id="{anchor}"></a>', f"## `{route}`", "", "影響先　" + "、".join(conditions), ""]
        for req in {k.partition("/")[0] for k in conditions}:
            references[req].append(f"- [`{route}`](operations.md#{anchor})")
        if "sample" in report:
            sample = report["sample"]
            lines.extend(
                [
                    f"HTTP {sample['status']}　商品DBの照合行数 {sample['count']}　"
                    + ", ".join(sample.get("columns", [])),
                    "",
                ]
            )
            continue
        lines.append(
            "　".join(f"{kind} {len(indexes)}件" for kind, indexes in report["outcomes"].items())
        )
        if report["read_only"]:
            responses = [execution["records"][i]["responses"][0] for i in report["outcomes"]["成功"]]
            lines.append(
                f"読取専用　公開仕様との照合 {len(responses)} 回。"
                f"配列の要素 {sum(r['rows'] for r in responses)} 件。"
                f"識別子の重複検査 {sum(r['identities'] for r in responses)} 件。"
                "公開列は各実行の responses、権限別の行集合は対応する試験の検査式を参照。"
            )
        for expected in report["required"] + report["optional"]:
            ids = report["observations"].get(expected, [])
            level = "必要" if expected in report["required"] else "許可"
            source = (
                "専用観測"
                if set(ids) & set(report["dedicated"])
                else "他の試験で同じ操作を観測"
                if ids
                else "未観測"
            )
            lines.append(
                f"- {level} `{expected}`　{source} {len(ids)}件" + (f"　例 {ids[0]}" if ids else "")
            )
        for effect, reason in report["excluded"].items():
            lines.append(f"- 対象外 `{effect}`　{reason}")
        lines.append("")
    (path / "operations.md").write_text("\n".join(lines) + "\n")
    return references


def publish(directory, graph, scope, execution):
    """再現に必要な引数と保証範囲を要件別に掲載する。"""
    path = directory / "obligations"
    path.mkdir(parents=True, exist_ok=True)
    references = publish_operations(path, execution, graph["reverse"])
    from tests.formal.proofs.sql_report import publish as publish_sql

    proof_report.publish(path, graph["proofs"])
    publish_sql(path, graph["sql"])

    publish_decisions(path, graph)
    publish_defects(path, graph)
    interleaving_evidence.publish(path, graph["interleavings"])
    migration_report.publish(path, graph["interruptions"])
    release_evidence.publish(path, graph["releasepair"])
    for name, data in (("graph", graph), ("scope", scope)):
        (path / f"{name}.json").write_text(json.dumps(data, ensure_ascii=False, sort_keys=True) + "\n")
    lines = [
        "# 受入条件と検証義務",
        "",
        f"実装 `{graph['commit']}`　試験用マージ `{graph['merge']}`",
        "",
        "対象数はそれぞれ独立に収集。実際に到達した式は要件別の試験結果に掲載する。",
        "静的な呼出候補と発行SQLは区別する。運用実測は別途確認する。",
        f"[一般定理 {len(graph['proofs']['theorems'])} 件の比較元・独立再検査と未証明部分](proofs.md)",
        "",
        f"[発行SQLから生成した命題 {len(graph['sql']['proofs'])} 件と実DBでの差分試験](sql-refinement.md)",
        "",
        "[操作別の発行SQLと確定行](operations.md)",
        "",
        "[欠陥を検出した検査式と変更前後のSQL](defects.md)",
        "",
        "[公開版の互換性・切り戻しと復元](releasepair.md)",
        "",
        "[移行の中断・再開・復元](interruptions.md)",
        "",
        "[競合と確定後の応答・再送結果](interleavings.md)",
        "",
        "[領域間の決定表、実行した入力、反例と回帰試験](decisions.md)",
        "",
        *[f"- {name}　{len(items)}件" for name, items in denominator(scope).items()],
        "",
        "## 変更影響",
        "",
        *[f"- `{source}`　{', '.join(keys)}" for source, keys in graph["impact"].items()],
        "",
        "## 逆引き",
        "",
        "リポジトリのルートで取得した証跡を指定し、主張ID、SQL、表名、移行版、検査式を検索する。",
        "",
        "```sh",
        "python -m tests.support.obligation_graph --graph evidence/obligations/graph.json --query 'table access_rights'",
        "```",
        "",
        "## 要件別の主張",
        "",
    ]
    for req in scope["requirements"]:
        lines.append(f"- [{req}]({req}.md)")
        page = [
            f"# {req} の検証義務",
            "",
            f"対象 `{graph['commit']}`",
            "",
            f"[実行した検査式・測定値と再現手順](../items/{req}.md)",
            "",
        ]
        for key, claim in graph["claims"].items():
            if not key.startswith(req + "/"):
                continue
            page.extend(
                [
                    f"## {key}",
                    "",
                    f"{claim['method']}　{claim['expected']}",
                    "",
                    f"仮定　{'、'.join(claim['assumptions'])}",
                    f"範囲　{claim['limit']}",
                    "",
                ]
            )
            for node in claim["tests"]:
                page.append(f"- [`{node}`](../items/{req}.md#{node_anchor(node)})")
            for name, row in graph["defects"]["results"].items():
                if key in row["claims"]:
                    page.append(f"- [必須欠陥　{name}](defects.md)　検出 `[{row['observation']}]`")
            for name, row in graph["interleavings"]["results"].items():
                if key in row["claims"]:
                    page.append(f"- [競合と再送　{name}](interleavings.md)")
            if key in graph["releasepair"]["claims"]:
                page.append("- [公開元とDB版ごとの切り戻し・再送・復元](releasepair.md)")
            if key in graph["interruptions"]["claims"]:
                page.append("- [全版の停止位置と再実行・取消・復元](interruptions.md)")
            if key in {claim for _, claim in THEOREMS.values()}:
                page.append("- [対応するLean命題と保証範囲](proofs.md)")
            if key in {v["claim"] for v in graph["sql"]["proofs"].values()}:
                page.append("- [発行SQL・対象行の証明と実DBでの回帰試験](sql-refinement.md)")
            if key in graph["traces"]:
                page.extend(["", "[独立例と実測の照合、最初の不一致と回帰試験](decisions.md)"])
                page.extend(["", "[確定行・発行SQLと検出した欠陥](../cross-layer-refinement.md)"])
            page.append("")
        if references[req]:
            page.extend(["## 関連する操作の観測", "", *references[req], ""])
        (path / f"{req}.md").write_text("\n".join(page) + "\n")
        item = directory / "items" / f"{req}.md"
        label = f"[検証義務、仮定と保証範囲](../obligations/{req}.md)"
        content = item.read_text()
        if label not in content:
            item.write_text(content.replace("## 受入条件", label + "\n\n## 受入条件", 1))
    (path / "README.md").write_text("\n".join(lines) + "\n")
    index = directory / "report.md"
    link = "[検証義務と変更影響の逆引き](obligations/README.md)"
    if link not in index.read_text():
        with index.open("a") as stream:
            stream.write(f"\n{link}\n")


def build(source, output, trace_path, base, body):
    from tests.formal.proofs import sql_check
    from tests.support.operation_contract import review

    commit = git("rev-parse", "HEAD").strip()
    scope = json.loads(source.read_text())
    if scope["commit"] != commit:
        raise ValueError("母集合の実装SHAが異なります")
    retired = compare(baseline(base), scope, body) if base else {}
    changed = (
        set(git("diff", "--no-renames", "--name-only", "-z", base, commit).split("\0"))
        if base
        else set()
    )
    inventory = current_inventory()
    source_traces = json.loads(trace_path.read_text())
    if source_traces["commit"] != commit:
        raise ValueError("実装再生のSHAが異なります")
    images = screenshot_targets()
    results = {
        req: observed_cases(output / "items" / f"{req}.xml", commit, images[req])
        for req in scope["requirements"]
    }
    direct, evidence, roles = connect(scope, inventory, results)
    traces = source_traces["claims"]
    execution = json.loads(source.with_name("operations.json").read_text())
    execution["contracts"] = review(scope["operations"], scope["tests"], execution, commit)
    reverse = index_graph(scope, inventory, direct, evidence, traces, execution)
    defects = link_defects(
        json.loads(source.with_name("defects.json").read_text()), commit, reverse, direct, scope
    )
    races = interleaving_evidence.link(
        json.loads(source.with_name("interleavings.json").read_text()),
        commit,
        reverse,
        inventory["claims"],
    )
    graph = {
        "sql": sql_check.link(
            json.loads(source.with_name("sql-refinement.json").read_text()),
            execution,
            commit,
            reverse,
            inventory["claims"],
        ),
        "proofs": proof_report.link(
            json.loads(source.with_name("proofs.json").read_text()),
            commit,
            os.getenv("PROOF_BASE", base),
            reverse,
            inventory["claims"],
        ),
        "interruptions": migration_report.link(source.parent, commit, reverse, direct, scope),
        "releasepair": release_evidence.link(
            json.loads(source.with_name("releasepair.json").read_text()),
            commit,
            reverse,
            inventory["claims"],
        ),
        "interleavings": races,
        "defects": defects,
        "commit": commit,
        "merge": os.getenv("GITHUB_SHA", "ローカル"),
        "base": base,
        "claims": inventory["claims"],
        "roles": roles,
        "retired": retired,
        "results": evidence,
        "traces": traces,
        "decisions": source_traces["decisions"],
        "reverse": reverse,
        "impact": {path: reverse[path] for path in sorted(changed) if path in reverse},
    }
    publish(output, graph, scope, execution)
    print(f"{len(direct)}ケース、{len(graph['claims'])}主張。分類 {dict(Counter(roles.values()))}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--scope", type=Path, default=Path("artifacts/formal/scope.json"))
    parser.add_argument("--traces", type=Path, default=Path("artifacts/formal/trace.json"))
    parser.add_argument("--output", type=Path, default=Path("evidence"))
    parser.add_argument("--graph", type=Path, default=Path("evidence/obligations/graph.json"))
    parser.add_argument("--query")
    parser.add_argument("--base")
    args = parser.parse_args()
    if args.query:
        graph = json.loads(args.graph.read_text())
        index = graph["reverse"]
        keys = index.get(args.query) or sorted(
            {k for ref in index if args.query in ref for k in index[ref]}
        )
        if not keys:
            raise SystemExit("該当する検証義務がありません")
        for key in keys:
            print(key, json.dumps(graph["claims"][key], ensure_ascii=False))
            for ref, related in index.items():
                if key in related:
                    print(" ", ref)
        return
    base, body = args.base, ""
    if os.getenv("GITHUB_EVENT_NAME") == "pull_request":
        pr = json.loads(Path(os.environ["GITHUB_EVENT_PATH"]).read_text())["pull_request"]
        if pr["head"]["sha"] != git("rev-parse", "HEAD").strip():
            raise ValueError("PR先端と実装SHAが異なります")
        base = git("merge-base", pr["base"]["sha"], "HEAD").strip()
        body = pr.get("body") or ""
    build(args.scope, args.output, args.traces, base, body)


if __name__ == "__main__":
    main()
