"""同じ合成入力から業務上の期待値、述語の解釈、隔離DBの応答と確定行を比べる。"""

from contextlib import contextmanager
from itertools import product

from sqlalchemy import create_engine
from sqlalchemy.pool import NullPool
from sqlalchemy.schema import CreateTable

from tests.formal.proofs.sql_input import ACCESS, ROSTER, RULES, TABLES, WRITES, parse

PRIMARY = "a/p/dev"
FIXTURES = {
    "lookup": [(PRIMARY,), ("missing",)],
    "holders": [("a", "dev", "approved"), ("a", "prod", "approved")],
    "rules": [("a", "alice", "p", "approved"), ("a", "bob", "p", "approved")],
    "revoke": [("revoked", 4, PRIMARY, 3), ("revoked", 3, PRIMARY, 2), ("revoked", 4, "missing", 3)],
    "admins": [('["bob"]', 4, "admin_roles", 3), ('["bob"]', 3, "admin_roles", 2)],
}
DEFECTS = {
    "environment": ("holders", 0, " AND access_rights.environment = ?", "", 1),
    "duplicates": (
        "rules",
        0,
        " AND access_rights.environment = scoped_operation_rules.environment",
        "",
        None,
    ),
    "null": ("rules", 0, " IS NULL", " IS NOT NULL", None),
    "stale": ("revoke", 1, " AND access_rights.revision = ?", "", 3),
    "stale_admin": ("admins", 1, " AND directory_tree.revision = ?", "", 3),
    "translation": ("holders", 0, " AND access_rights.environment = ?", "", 1),
}


def seed():
    """相手・商品・環境の異なる権利、承認前・個人の権利、別名簿を混ぜる。"""
    rights = []
    for asset, project, env, subject, status in (
        ("a", "p", "dev", None, "approved"),
        ("a", "p", "prod", None, "approved"),
        ("a", "p", "dev", "bob", "approved"),
        ("a", "q", "dev", None, "pending"),
        ("b", "p", "dev", None, "approved"),
    ):
        key = f"{asset}/{project}/{env}" + ("/" + subject if subject else "")
        rights.append(
            dict(
                id=key,
                asset_id=asset,
                project=project,
                environment=env,
                applicant="alice",
                subject=subject,
                decision_note="same",
                submission="{}",
                stage=None,
                reason="trial",
                status=status,
                revision=3,
                approval_basis="manual",
                approval_request_id=f"req-{key}",
                approval_revision=3,
            )
        )
    rules = [
        dict(asset_id="a", environment=env, project=p, subject=u, ops='["read"]', revision=1)
        for env, p, u in (
            ("dev", "p", "alice"),
            ("prod", "p", "alice"),
            ("dev", "q", "alice"),
            ("dev", "p", "other"),
        )
    ]
    tree = [
        dict(id="admin_roles", units='["alice","bob"]', revision=3),
        dict(id="other", units="[]", revision=3),
    ]
    return {ACCESS.name: rights, RULES.name: rules, ROSTER.name: tree}


def selection(rows, ordered=False):
    # 行集合ではなく多重集合。同じ値が二度現れたときにも差分を残す。
    result = [list(row) for row in rows]
    return {"count": len(result), "rows": result if ordered else sorted(result, key=repr)}


def persisted(before, after, count):
    by_id = {row["id"]: row for row in before}
    changed = {
        row["id"]: sorted(k for k, v in row.items() if by_id[row["id"]][k] != v)
        for row in after
        if row != by_id[row["id"]]
    }
    return dict(count=count, changed=changed, rows=sorted(after, key=lambda row: row["id"]))


def business(name, args, data):
    """業務上の選択・変更をSQLの変換器から独立に計算する。"""
    rights = data[ACCESS.name]
    if name == "lookup":
        return selection([r[k] for k in ACCESS.c.keys()] for r in rights if r["id"] == args[0])
    if name == "holders":
        return selection(
            (r["project"], r["subject"])
            for r in rights
            if (r["asset_id"], r["environment"], r["status"]) == (*args[:2], "approved")
        )
    if name == "rules":
        visible = []
        for rule in data[RULES.name]:
            if (rule["asset_id"], rule["subject"], rule["project"]) != args[:3]:
                continue
            for grant in rights:
                if grant["subject"] is not None or grant["status"] != "approved":
                    continue
                if all(rule[k] == grant[k] for k in ("asset_id", "project", "environment")):
                    visible.append(rule)
        return selection(
            (
                [r[k] for k in RULES.c.keys()]
                for r in sorted(visible, key=lambda r: (r["project"], r["environment"]))
            ),
            True,
        )
    rows = rights if name == "revoke" else data[ROSTER.name]
    version = args[3]
    key = args[2] if name == "revoke" else "admin_roles"
    patch = {"status": "revoked"} if name == "revoke" else {"units": args[0]}
    expected = [
        dict(r, **patch, revision=version + 1) if (r["id"], r["revision"]) == (key, version) else r
        for r in rows
    ]
    return persisted(rows, expected, int(rows != expected))


def interpret(plan, args, data):
    """受理した比較だけを評価する。WHEREとONでは真だけが残る。"""

    def matches(row):
        for _, left, right in plan["conditions"]:
            if right is None:
                if row[left] is not None:
                    return False
            else:
                value = args[right] if isinstance(right, int) else row[right]
                if row[left] is None or value is None or row[left] != value:
                    return False
        return True

    table = plan["table"]
    rows = data[table]

    def qualify(source, r):
        return {source + "." + k: v for k, v in r.items()}

    if plan["assignments"]:
        patch = {col: args[pos] for col, pos in plan["assignments"].items()}
        chosen = [matches(qualify(table, r)) for r in rows]
        updated = [r | patch if hit else r for r, hit in zip(rows, chosen, strict=True)]
        return persisted(rows, updated, sum(chosen))
    sides = [table] + ([ACCESS.name] if any(op == "on" for op, _, _ in plan["conditions"]) else [])
    relation = [[qualify(source, r) for r in data[source]] for source in sides]
    pairs = [{k: v for part in pair for k, v in part.items()} for pair in product(*relation)]
    selected = sorted(filter(matches, pairs), key=lambda r: tuple(r[k] for k in plan["order"]))
    return selection(([r[k] for k in plan["fields"]] for r in selected), bool(plan["order"]))


@contextmanager
def isolated(url):
    """接続専用の一時表だけを使用する。commit後も同じ接続から確定値を読む。"""
    engine = create_engine(url, poolclass=NullPool)
    try:
        with engine.connect() as conn:
            if conn.dialect.name == "postgresql":
                conn.exec_driver_sql("SET search_path TO pg_temp")
                version = conn.exec_driver_sql("SHOW server_version").scalar_one()
            elif conn.dialect.name == "sqlite" and not engine.url.database:
                version = conn.exec_driver_sql("SELECT sqlite_version()").scalar_one()
            else:
                raise ValueError("一時DBの指定が不正です")
            for table in TABLES.values():
                ddl = str(CreateTable(table).compile(conn))
                if ddl.count("CREATE TABLE ") != 1:
                    raise ValueError("一時表の定義が不明")
                conn.exec_driver_sql(ddl.replace("CREATE TABLE ", "CREATE TEMPORARY TABLE "))
            conn.commit()
            yield conn, version
    finally:
        engine.dispose()


def execute(conn, name, sql, args, data):
    for source, rows in data.items():
        table = TABLES[source]
        conn.execute(table.delete())
        if rows:
            conn.execute(table.insert(), rows)
    conn.commit()
    if conn.dialect.name == "postgresql":
        sql = sql.replace("?", "%s")
    result = conn.exec_driver_sql(sql, tuple(args))
    if name in WRITES:
        count = result.rowcount
        conn.commit()
        table = ROSTER if name == "admins" else ACCESS
        confirmed = [dict(r) for r in conn.execute(table.select()).mappings()]
        return persisted(data[table.name], confirmed, count)
    return selection(result, name == "rules")


def compare(conn, row, name, case, data, defect=None):
    """変換だけの欠陥では、実DBに渡すSQLも引数も変えない。"""
    base = row["sql"]
    args = FIXTURES[name][case]
    expected = business(name, args, data)
    sql, params, plan = base, args, row["plan"]
    if defect:
        operation, index, old, new, position = DEFECTS[defect]
        if (operation, index) != (name, case) or base.count(old) != 1:
            raise ValueError(f"{defect} 変異箇所の不一致")
        broken = base.replace(old, new)
        if defect == "translation":
            plan = {
                **plan,
                "conditions": [c for c in plan["conditions"] if c[1] != "access_rights.environment"],
            }
        else:
            sql = broken
            if position is not None:
                params = args[:position] + args[position + 1 :]
    # 欠陥版のSQLも、検証済みの式の指定箇所だけを置き換える。
    if parse(base) != row["plan"]:
        raise ValueError("採取時の式との不一致")
    model = interpret(plan, args, data)
    observed = execute(conn, name, sql, params, data)
    return dict(expected=expected, model=model, observed=observed)
