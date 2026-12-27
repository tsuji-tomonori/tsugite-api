"""移行の両方向の停止位置を版グラフ・Quint・ORMと照合し、要件と復元結果を結び付ける。"""

import json
import re
from pathlib import Path

BACKFILL = "発行時刻を未設定の行だけに補填"
VERSION = "版記録"
SETUP = "CREATE TABLE alembic_version"
TEST = "packages/database/tests/test_table_migrations.py::test_interrupted_revision_matrix[sqlite]"


def recovery_class(step):
    if step == VERSION or re.fullmatch(r"(?:CREATE|DROP) INDEX .+", step):
        return "可逆"
    if step == BACKFILL:
        return "一方向・初回時刻を保持"
    if step == SETUP:
        return "一方向・空の版管理表を再利用"
    if re.fullmatch(
        r"(?:CREATE|DROP) TABLE IF (?:NOT )?EXISTS \w+|ALTER TABLE \w+ (?:ADD|DROP) COLUMN .+", step
    ):
        return "利用前のみ可逆・利用後は別途復元"
    raise ValueError(f"取消時の保存方針が不明です {step}")


def expected_schema(specs, number):
    preserved = {}
    additions = []
    for table, spec in specs.items():
        if not 0 < spec["createdAt"] <= number:
            continue
        if spec["createdAt"] == number:
            additions.append(f"{table} 空表")
            continue
        future = {name for rev, name in spec["additions"] if rev >= number}
        preserved[table] = sorted({c.split("|")[0] for c in spec["columns"]} - future)
        for rev, name in spec["additions"]:
            if rev != number:
                continue
            initial = "NULL"
            if name in spec["backfilled"]:
                if (number, table, name) != (5, "api_keys", "created"):
                    raise ValueError(f"{table}.{name}: 補填の変換規則が未定義です")
                initial = "未設定時のみ移行時刻"
            additions.append(f"{table}.{name} {initial}")
    return preserved, sorted(additions)


def changes(steps, direction, indexes):
    """文の有無は中断試験の件数とは別に宣言から検査する。新設表の索引は表と同時に消える。"""
    if steps[-1:] != [VERSION] or steps.count(VERSION) != 1:
        raise ValueError("未完了の版または先行した版記録")
    fields = []
    for step in steps[:-1]:
        recovery_class(step)
        if step == BACKFILL:
            fields.append(BACKFILL)
        elif creation := re.fullmatch(r"CREATE INDEX IF NOT EXISTS (\w+) ON (\w+) \(([\w, ]+)\)", step):
            name, table, columns = creation.groups()
            if direction != "upgrade" or name in indexes:
                raise ValueError("未分類の索引の作成")
            indexes[name] = (table, columns.split(", "))
        elif step.startswith("DROP INDEX IF EXISTS ") and direction == "downgrade":
            fields.append("index " + step.split()[-1])
        elif step.startswith("CREATE TABLE" if direction == "upgrade" else "DROP TABLE"):
            fields.append(step.split()[-1])
        elif alter := re.fullmatch(r"ALTER TABLE (\w+) (ADD|DROP) COLUMN (\w+)(?: .+)?", step):
            table, action, column = alter.groups()
            if (action == "ADD") != (direction == "upgrade"):
                raise ValueError("列変更の向きが逆です")
            fields.append(f"{table}.{column}")
        else:
            raise ValueError(f"移行計画にない操作です {step}")
    return sorted(fields)


def validate_trials(rows, plan, before, after, previous, target, direction):
    """停止位置と直前直後の連続性、確定した版、実行ごとの比較値と再開手順を検査する。"""
    if len(rows) != 2 * len(plan) or not plan:
        raise ValueError(f"{target}: 停止位置の不足または重複")
    prior = before
    for i, step in enumerate(plan):
        for j, edge in enumerate(("before", "after")):
            row = rows[2 * i + j]
            complete = i + j == len(plan)
            version = target if complete else previous
            if (row["position"], row["step"], row["edge"], row["class"]) != (
                i,
                step,
                edge,
                recovery_class(step),
            ):
                raise ValueError(f"{target}: 停止位置・復元区分が異なります")
            if row["complete"] is not complete or row["version"] != (
                [] if version == "base" else [version]
            ):
                raise ValueError(f"{target}: 途中で版が進んだか完了しています")
            if row["state"] != row["expected_partial"] or (j == 0 and row["state"] != prior):
                raise ValueError(f"{target}: 中断時点の状態不一致")
            prior = row["state"]
            special = step == BACKFILL and j == 0
            action = "同じ版へ再開"
            if complete:
                action = "確定確認後の再適用"
            elif direction == "downgrade" and i + j:
                action = "退避から別DBへ復元した後に取消"
            elif special:
                action = "一行補填済みから未設定行だけ再開"
            expected = row["expected"]
            if (
                row["action"] != action
                or row["result"] != "再開・再適用とも一致"
                or not re.fullmatch("[a-f0-9]{64}", expected)
                or (expected == after) == special
                or row["observed"] != expected
                or row["reapplied"] != expected
                or (complete and prior != after)
                or set(row["change"]) != {"columns", "indexes", "rows"}
            ):
                raise ValueError(f"{target}: 再開・復元・再適用の結果が異なります")


def validate(data, commit, dialect, specs):
    from alembic.config import Config
    from alembic.script import ScriptDirectory
    from tsugite_db.models import Base

    from packages.database.tests.test_table_migrations import declaration

    scripts = ScriptDirectory.from_config(Config("packages/database/alembic.ini"))
    rows = data["revisions"]
    ordered = list(reversed(list(scripts.walk_revisions())))
    model = Path("tests/formal/tables/alembic_version.qnt").read_text()
    if (
        data["commit"] != commit
        or data["dialect"] != dialect
        or set(rows) != {s.revision for s in ordered}
        or declaration(model, "latest") != int(scripts.get_current_head())
    ):
        raise ValueError(f"{dialect}: 対象SHA・方言・版の不一致")
    setup = data["bootstrap"]
    previous = rows[ordered[0].revision]["before"]
    validate_trials(setup, [SETUP], setup[0]["state"], previous, "base", "base", "bootstrap")
    indexes = {}
    for migration in ordered:
        revision = migration.revision
        row = rows[revision]
        prior = migration.down_revision or "base"
        preserved, additions = expected_schema(specs, int(revision))
        if (
            row["before"] != previous
            or row["prior"] != prior
            or row["preserved"] != preserved
            or sorted(row["introduced"]) != additions
            or row["populated"] != row["restored"]
            or row["parallel"]["observed"] != row["after"]
            or row["parallel"]["outcome"]
            not in {"同じ結果", "版記録の重複を拒否", "版記録の更新件数が0のため中止"}
        ):
            raise ValueError(f"{revision}: 保存列・初期値・利用後の復元または同時起動が不一致")
        previous = row["restored"]
        extra = [name.split()[0] for name in additions]
        added = {}
        plan = row["plan"]
        if changes(plan["upgrade"], "upgrade", added) != sorted(
            extra + ([BACKFILL] if revision == "005" else [])
        ):
            raise ValueError(f"{revision}: 必要なDDL・補填が一致しません")
        drops = ["index " + name for name, (table, _) in added.items() if table not in extra]
        if (
            changes(plan["downgrade"], "downgrade", {}) != sorted(extra + drops)
            or indexes.keys() & added.keys()
        ):
            raise ValueError(f"{revision}: 取消時のDDLが一致しません")
        indexes.update(added)
        trials = row["trials"]
        if {r["direction"] for r in trials} != {"upgrade", "downgrade"} or set(plan) != {
            "upgrade",
            "downgrade",
        }:
            raise ValueError(f"{revision}: 実行方向が未分類です")
        for direction, start, end, old, new in (
            ("upgrade", "before", "after", prior, revision),
            ("downgrade", "after", "before", revision, prior),
        ):
            validate_trials(
                [r for r in trials if r["direction"] == direction],
                plan[direction],
                row[start],
                row[end],
                old,
                new,
                direction,
            )
    if indexes != {
        i.name: (t.name, list(i.columns.keys())) for t in Base.metadata.sorted_tables for i in t.indexes
    }:
        raise ValueError("実行した索引とORMの宣言が異なります")


def link(directory, commit, reverse, direct, scope):
    from packages.database.tests.test_table_migrations import contracts

    reports = {}
    claims = set(direct[TEST])
    if not claims:
        raise ValueError("中断・復元の検証義務がありません")
    for dialect in ("sqlite", "postgresql"):
        report = json.loads((directory / f"interruptions-{dialect}.json").read_text())
        validate(report, commit, dialect, contracts())
        if report["revisions"].keys() != scope["revisions"].keys():
            raise ValueError("中断した版と対象版が異なります")
        for revision, row in report["revisions"].items():
            sources = [
                "revision " + revision,
                scope["revisions"][revision]["file"],
                "packages/backend/src/app/migrate.py",
                *(f"tests/support/migration_{name}.py" for name in ("state", "resumption", "report")),
                *(f"migration {revision} {step}" for steps in row["plan"].values() for step in steps),
            ]
            for ref in sources:
                reverse[ref] = sorted(set(reverse.get(ref, ())) | claims)
        reports[dialect] = report
    return {"claims": sorted(claims), "dialects": reports}


def publish(path, verification):
    lines = [
        "# 移行の中断と再開",
        "",
        "版管理表を空のDBに作成する前後から、両方向の各文の前後までを別接続で検査する。",
        "試験用DBの自動確定とDSQLの列・非同期索引を模擬した検査を区別する。DSQL実機での中断・復旧は未測定。",
        "中断中は調査と同じ版への再開、または退避の復元だけを認める。先端版・列・有効な索引を確認するまで新アプリの配備と初期登録を進めない。既存クライアントの停止は保証しない。",
        "取消で破棄できるのは使用前の空表・NULL・未使用の自動補填値に限る。使用後は新しい列も含め全行を保護し、別領域へ退避を復元して照合する。",
        "JSONの preserved は保存列、change は停止時点の差分、expected・observed・reapplied はスキーマと全行の比較値。試験値は合成した3行で、利用者の値を記録しない。",
        "",
        "専用の空のPostgreSQLへの接続先を TABLE_TEST_POSTGRES_URL に設定して実行する。",
        "",
        "```sh",
        "MIGRATION_TRACES=artifacts/formal/tables uv run --locked --all-packages pytest -q packages/database/tests/test_table_migrations.py::test_interrupted_revision_matrix",
        "```",
        "",
    ]
    for dialect, data in verification["dialects"].items():
        name = f"interruptions-{dialect}.json"
        (path / name).write_text(json.dumps(data, ensure_ascii=False, sort_keys=True) + "\n")
        count = len(data["bootstrap"]) + sum(len(row["trials"]) for row in data["revisions"].values())
        lines.extend(
            [
                f"## {dialect}",
                "",
                f"実装 `{data['commit']}`　{count}か所で再開・再適用が一致。[各停止位置・手順・差分]({name})",
                "",
                "|版|新設と初期値|中断数|同時起動|利用後の別領域への復元|",
                "|---|---|---:|---|---|",
            ]
        )
        for revision, row in sorted(data["revisions"].items()):
            details = "、".join(row["introduced"]) or "索引のみ"
            lines.append(
                f"|{revision}|{details}|{len(row['trials'])}|{row['parallel']['outcome']}|全列一致|"
            )
        lines.append("")
    (path / "interruptions.md").write_text("\n".join(lines) + "\n")
