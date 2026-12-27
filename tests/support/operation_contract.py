"""実登録と到達可能なSQLを分母とし、同じ要求で確定したCRUDだけを検証義務の観測に数える。"""

import argparse
import json
import re
from collections import defaultdict
from hashlib import sha256
from pathlib import Path

from app.authorization.policy import API_ACTIONS

from tests.support.operation_rows import APPLY, ASSIGN, AUTHORIZER, INSTALL, INVOCATION, REMOVE, TRANSFER
from tests.support.table_crud import BACKEND, CONTRACTS, model_operations

# 静的な呼出グラフに現れないORMの関連保存、タプルで返る更新対象と相関サブクエリ。
INDIRECT = {
    INSTALL: {"C asset_routes": "商品に関連付けた呼出名を同時に保存"},
    "POST /api/apis": {"C asset_routes": "初回の呼出名を予約"},
    "PUT /api/apis/{key}": {"C asset_routes": "未設定の呼出名だけを追加"},
    ASSIGN: {"U access_rights": "利用申請の担当変更", "U assets": "公開審査の担当変更"},
    TRANSFER: {"U affiliations": "移管先の解除済み所属を再有効化"},
}
# コード上の分岐は通るが、その呼出条件では当該操作を確定できない。
UNREACHABLE = {
    (APPLY, "U assets"): "公開版の同時変更を検出する自己代入。版条件付きSQLと差分なしを別途検査",
    ("POST /api/credentials", "U credential_leases"): "新規キーだけを使うため既存枠は更新しない",
    (REMOVE, "U assets"): "参照中の商品があれば移管先なしの廃止は拒否される",
    (TRANSFER, "U credential_rules"): "移管では本人別の追加制限が残るため旧版保護の解除処理は呼ばない",
    ("GET /api/dashboard", "R invocation_units"): "部署指定のない集計は現在の権限で絞る",
}
GUARD = "UPDATE assets SET published=assets.published WHERE assets.id = ? AND assets.revision = ? RETURNING id"
LOGS = {"C audit_events", "C invocation_logs", "C invocation_units"}


def contract(operation):
    path = operation["route"]
    sources = defaultdict(set)
    for effect in operation["sql"]:
        verb, table, caller = effect.split()
        sources[verb + " " + table].add(caller)
    for effect, reason in INDIRECT.get(path, {}).items():
        sources[effect].add(reason)
    if path.startswith("PUT /api/provider-inquiries/"):
        sources["U provider_inquiries"].add("本人確認した受付行の担当、返信または回答確認")
    if path in {"GET /api/notifications", "GET /api/notifications/count", "GET /api/dashboard"}:
        sources["R notice_reads"].add("本人の既読を除外する相関サブクエリ")
    required = set(sources)
    exclusions = {
        effect: reason
        for (route, effect), reason in UNREACHABLE.items()
        if route == path and effect in required
    }
    if (
        sources.get("R assets") == {"app.core.catalog.record"}
        and operation.get("asset_lookup") == ["app.authorization.boundary.portal_access"]
        and API_ACTIONS.get(path) != "asset_owner"
    ):
        exclusions["R assets"] = "共通認可の提供者照合はこの操作の権限区分では使わない"
    for effect in exclusions:
        required.remove(effect)
    allowed = set(required)
    if "R assets" in allowed:
        allowed.add("R asset_routes")  # Asset.route は joined で読み込む。
    if "C catalog_activity" in allowed:
        allowed.add("R catalog_activity")  # SQLiteの競合判定に伴う読取り。
    if "U provider_inquiries" in allowed:
        allowed.add("R provider_inquiries")
    return required, allowed, exclusions, {k: sorted(v) for k, v in sources.items()}


def command(sql):
    if sql.startswith("SELECT "):
        return None
    match = re.match(r"^(INSERT INTO|UPDATE|DELETE FROM) ([a-z_]+) ", sql)
    if not match:
        raise ValueError("未解決のSQL文です")
    return {"INSERT INTO": "C", "UPDATE": "U", "DELETE FROM": "D"}[match[1]] + " " + match[2]


def observe(record, queries, commands, allowed):
    route = record["route"]
    status = record["status"]
    context = f"{route} {record['test']} HTTP {status}"
    actual = {"R " + name for name in record["read"]}
    delta = {d["verb"] + " " + d["table"] for d in record["changes"]}
    committed = set()
    guards = 0
    competing = 0
    for stmt in record["sql"]:
        key = stmt["id"]
        if key not in queries or stmt["outcome"] not in {"commit", "rollback"} or not stmt["origin"]:
            raise ValueError(f"{context}: SQL出所・取引結果が不明 {key}")
        effect = commands[key]
        if effect is None:
            continue
        if effect == "U access_rights" and stmt["origin"].endswith(":revoke_during_read"):
            node = record["test"]
            module = "packages/backend/tests/test_decision_replay.py::"
            replay = node == module + "test_business_examples[interrupt]" or (
                node.startswith(module + "test_adjacent_transitions[")
                and "revokeBeforeForward" in node.partition("[")[2].rstrip("]").split("-")
            )
            original = "packages/backend/tests/test_quint_grants.py"
            if (
                INVOCATION not in route
                or status != 403
                or not (
                    replay
                    and stmt["origin"].startswith("tests/support/decision_replay.py:")
                    or node == original + "::test_grant_history[grants.handoffTest]"
                    and stmt["origin"].startswith(original + ":")
                )
                or stmt["outcome"] != "commit"
            ):
                raise ValueError(f"{context}: 外部取消の取り違え")
            competing += 1
            continue
        if route == APPLY and queries[key] == GUARD:
            guards += int(stmt["outcome"] == "commit")
            continue
        if effect not in allowed:
            raise ValueError(f"{context}: 許可外の発行SQL {effect} {stmt['origin']}")
        if stmt["outcome"] == "commit":
            committed.add(effect)
    if competing != len(record["competing"]) or competing > 1:
        raise ValueError(f"{context}: 別取引の行差分が不一致")
    if route == APPLY and 200 <= status < 300 and guards != 1:
        raise ValueError(f"{context}: 公開版の競合検査SQLがありません")
    if extra := (actual | delta) - allowed:
        raise ValueError(f"{context}: 許可外の表操作 {sorted(extra)}")
    if missing := delta - committed:
        raise ValueError(f"{context}: 確定SQLのない行差分 {sorted(missing)}")
    if not 200 <= status < 400:
        permitted = set()
        if INVOCATION in route or route == AUTHORIZER:
            permitted.update(LOGS)
        if INVOCATION in route and status in {429, 502, 503, 504}:
            # 上流自身が返した失敗応答も、予約した枠と閾値到達の通知は履歴に残す。
            permitted.update({"C notices", "U alert_rules", "U upstream_limits"})
        if forbidden := (committed | delta) - permitted:
            raise ValueError(f"{context}: 拒否・例外時の業務更新 {sorted(forbidden)}")
    return actual | delta, sorted(committed - delta), guards


def review(operations, cases, source, commit):
    if not commit or source["commit"] != commit or source["passed"] is not True:
        raise ValueError("実装SHAが異なるか、実行が中断・失敗しています")
    queries = source["queries"]
    if not queries or any(sha256(sql.encode()).hexdigest()[:20] != k for k, sql in queries.items()):
        raise ValueError("SQL原本が空または識別子が一致しません")
    commands = {key: command(q) for key, q in queries.items()}
    grouped = defaultdict(list)
    for number, record in enumerate(source["records"]):
        if record["test"] not in cases:
            raise ValueError(f"未収集の観測ケース {record['test']}")
        grouped[record["route"]].append((number, record))
    result = {}
    samples = source.get("samples", {})
    if samples.keys() != {name for name, op in operations.items() if "sql" not in op}:
        raise ValueError("商品APIの観測先と実登録が一致しません")
    models = model_operations()
    for name, op in operations.items():
        if "sql" not in op:
            sample = samples[name]
            reading = not (name.endswith("/health_health_get") or name == "sample/HEAD /")
            if (
                not 200 <= sample["status"] < 300
                or bool(sample["sql"]) != reading
                or any(command(q) is not None for q in sample["sql"])
            ):
                raise ValueError(f"{name}: 商品APIの必須検索または書込禁止に違反")
            result[name] = {
                "route": sample["route"],
                "required": ["R records"] if reading else [],
                "otherwise": "禁止",
                "observations": {"R records": sample["sql"]} if reading else {},
                "sample": sample,
                "basis": op["reason"],
            }
            continue
        route = op["route"]
        required, allowed, excluded, sources = contract(op)
        seen = defaultdict(list)
        outcomes = defaultdict(list)
        unchanged = {}
        guards = []
        for effect in allowed:
            verb, table = effect.split()
            if verb not in models[table]:
                raise ValueError(f"{route}: 物理表のQuintで禁止された操作 {effect}")
        for index, record in grouped.pop(route, []):
            actual, no_changes, guard = observe(record, queries, commands, allowed)
            kind = (
                "成功"
                if 200 <= record["status"] < 400
                else "拒否"
                if 400 <= record["status"] < 500
                else "例外"
            )
            if len(record.get("statuses", [])) > 1:
                outcomes["同時実行"].append(index)
                # 区間全体の行差分を個々の要求が確定した結果として扱わない。
                continue
            outcomes[kind].append(index)
            for effect in actual:
                seen[effect].append(index)
            if no_changes:
                unchanged[index] = no_changes
            if guard:
                guards.append(index)
        if not outcomes.get("成功") or (required - seen.keys()):
            raise ValueError(f"{route}: 未観測の成功または必要なCRUD {sorted(required - seen.keys())}")
        read_only = route.startswith(("GET ", "POST ", "DELETE ")) and all(
            effect.startswith("R ") for effect in allowed
        )
        if read_only:
            for number in outcomes["成功"]:
                recorded = source["records"][number].get("responses", [])
                if (
                    len(recorded) != 1
                    or not recorded[0]["format"]
                    or not 0 <= recorded[0]["identities"] <= recorded[0]["rows"]
                ):
                    raise ValueError(f"{route} 実行{number} 読取結果の照合がありません")
        dedicated = {
            i
            for indexes in seen.values()
            for i in indexes
            if route
            in CONTRACTS.get(source["records"][i]["test"].partition("[")[0].removeprefix(BACKEND), {})
        }
        result[name] = {
            "route": route,
            "required": sorted(required),
            "optional": sorted(allowed - required),
            "otherwise": "禁止",
            "excluded": excluded,
            "basis": sources,
            "observations": dict(seen),
            "outcomes": dict(outcomes),
            "unchanged": unchanged,
            "guards": guards,
            "dedicated": sorted(dedicated),
            "read_only": read_only,
        }
    if grouped:
        raise ValueError(f"未登録の経路 {sorted(grouped)}")
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("observations", type=Path)
    parser.add_argument("--scope", type=Path)
    args = parser.parse_args()
    if args.scope:
        scope = json.loads(args.scope.read_text())
    else:
        from tests.support.obligation_scope import scope as collect

        scope = collect()
    data = json.loads(args.observations.read_text())
    report = review(scope["operations"], scope["tests"], data, scope["commit"])
    args.observations.with_name("contracts.json").write_text(
        json.dumps(report, ensure_ascii=False, sort_keys=True) + "\n"
    )
    print(
        f"{len(report)}操作・{sum(len(r['required']) for r in report.values())}件の必要なCRUDを確認しました"
    )


if __name__ == "__main__":
    main()
