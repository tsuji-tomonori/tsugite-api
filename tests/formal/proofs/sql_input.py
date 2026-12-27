"""合成データで実際に発行したSQLを、限定した文法で列・述語・型付き引数に分ける。"""

import re
from dataclasses import dataclass

from tsugite_db.models import Access, DirectoryTree, ScopedOperationRule

from tests.formal.proofs.verify import CLAIMS, digest

ACCESS = Access.__table__
RULES = ScopedOperationRule.__table__
ROSTER = DirectoryTree.__table__
TABLES = {t.name: t for t in (ACCESS, RULES, ROSTER)}


@dataclass(frozen=True)
class Target:
    claim: str
    test: str
    route: str
    caller: str
    table: str
    parameters: tuple[str, ...]


GRANT = "test_grant_history[grants.handoffTest]"
RETIRE = "test_active_entitlements_follow_effective_lifecycle"
TARGETS = {
    "lookup": Target(
        CLAIMS["noForward"][1],
        GRANT,
        "GET /api/invoke/{key}/{environment}/{project}/{tail:path}",
        "invocation.py:authorize",
        ACCESS.name,
        ("pk_1",),
    ),
    "holders": Target(
        f"REQ-028/AC-06/{RETIRE}",
        RETIRE,
        "PUT /api/apis/{key}/version-retirement/{environment}",
        "versions.py:schedule_retirement",
        ACCESS.name,
        ("asset_id_1", "environment_1", "status_1"),
    ),
    "rules": Target(
        CLAIMS["noForward"][1],
        GRANT,
        "GET /api/apis/{key}",
        "detail.py:detail",
        RULES.name,
        ("asset_id_1", "subject_1", "project_1", "status_1"),
    ),
    "revoke": Target(
        CLAIMS["onlyOnce"][1],
        "test_grant_history[grants.reapplyTest]",
        "POST /api/requests/{key}/{project}/{environment}",
        "decide.py:decide",
        ACCESS.name,
        ("status", "revision", "access_rights_id", "access_rights_revision"),
    ),
    "admins": Target(
        CLAIMS["lastAdmin"][1],
        "test_admin_role_handover[administrators.handoverTest]",
        "PUT /api/members/{subject}/admin-role",
        "admin_roles.py:update_admin_role",
        ROSTER.name,
        ("units", "revision", "directory_tree_id", "directory_tree_revision"),
    ),
}
WRITES = {"revoke", "admins"}


def parse(sql):
    """全文を消費する。括弧、リテラル、別名、追加の句、複数文を黙って落とさない。"""
    fields, updates, order, joins = [], [], [], []
    if select := re.fullmatch(
        r"SELECT ([a-z_., ]+) FROM ([a-z_]+)(?: JOIN ([a-z_]+) ON (.+?))? WHERE (.+?)(?: ORDER BY ([a-z_., ]+))?",
        sql,
    ):
        columns, table, joined, on, where, ordering = select.groups()
        fields = columns.split(", ")
        if joined:
            if (table, joined) != (RULES.name, ACCESS.name):
                raise ValueError("未対応の結合")
            joins = on.split(" AND ")
        if ordering:
            order = ordering.split(", ")
    elif update := re.fullmatch(r"UPDATE ([a-z_]+) SET (.+?) WHERE (.+)", sql):
        table, assignments, where = update.groups()
        updates = assignments.split(", ")
    else:
        raise ValueError("未対応のSQL構文")
    if table not in TABLES:
        raise ValueError("対象外の表")
    sources = [table, *([ACCESS.name] if joins else [])]
    binds = []

    def column(reference):
        name, _, field = reference.partition(".")
        if name not in sources or field not in TABLES[name].c:
            raise ValueError(f"未対応の列 {reference}")
        return TABLES[name].c[field]

    def bind(reference):
        binds.append(reference)
        return len(binds) - 1

    for name in fields + order:
        column(name)
    assignments = {}
    for expression in updates:
        field, op, value = expression.partition("=")
        if not op or value != "?" or field in assignments:
            raise ValueError("未対応の代入")
        reference = f"{table}.{field}"
        column(reference)
        assignments[field] = bind(reference)
    conditions = []
    for clause, expressions in (("on", joins), ("where", where.split(" AND "))):
        for expr in expressions:
            left, _, op = expr.partition(" ")
            col = column(left)
            if op == "IS NULL" and col.nullable:
                right = None
            elif col.nullable:
                raise ValueError("NULL可能な比較は IS NULL に限る")
            elif op in ("= ?", "IN (?)"):
                right = bind(left)
            elif op.startswith("= "):
                right = op[2:]
                other = column(right)
                if other.nullable or str(col.type) != str(other.type):
                    raise ValueError("結合する型の不一致")
            else:
                raise ValueError(f"未対応の述語 {expr}")
            conditions.append([clause, left, right])
    return dict(
        table=table,
        fields=fields,
        assignments=assignments,
        conditions=conditions,
        order=order,
        bindings=[[ref, str(column(ref).type)] for ref in binds],
    )


def translate(name, sql, event):
    """SQLAlchemyのコンパイル順・DBの列型と変換時の位置を突き合わせる。"""
    target = TARGETS[name]
    try:
        plan = parse(sql)
        if plan["table"] != target.table or bool(plan["assignments"]) != (name in WRITES):
            raise ValueError("操作種別または表の変更")
        if name in WRITES and (event["outcome"], event["rowcount"]) != ("commit", 1):
            raise ValueError("更新は未確定または件数違い")
        order = [f"{RULES.name}.{c}" for c in ("project", "environment")] if name == "rules" else []
        if plan["order"] != order:
            raise ValueError("並べ替えの変更")
        bindings = event.get("bindings", [])
        if (
            event.get("literal", True)
            or event["batch"] != 1
            or event.get("arity") != len(bindings)
            or len(bindings) != sql.count("?")
            or tuple(key for key, _ in bindings) != target.parameters
            or [kind for _, kind in bindings] != [kind for _, kind in plan["bindings"]]
        ):
            raise ValueError("引数の型・順序・個数またはリテラル")
        if digest(sql)[:20] != event["id"]:
            raise ValueError("SQL識別子の変更")
    except ValueError as error:
        raise ValueError(f"{target.claim} {name} {event['id']} {error}") from error
    return plan


def select(execution):
    """呼出経路・操作・発行元で選び、同じ経路に異なるSQLが現れたら停止する。"""
    found, excluded = {}, {}
    for number, record in enumerate(execution["records"]):
        route = record["route"]
        for index, event in enumerate(record["sql"]):
            sql = execution["queries"][event["id"]]
            for name, target in TARGETS.items():
                caller = re.sub(r":\d+:", ":", event["origin"].split("/")[-1])
                if (
                    route != target.route
                    or caller != target.caller
                    or not record["test"].endswith("::" + target.test)
                    or name == "revoke"
                    and not record.get("revocation")
                ):
                    continue
                if name in WRITES:
                    if not re.search(rf"\bUPDATE {target.table}\b", sql):
                        continue
                elif not re.search(rf"\bFROM {target.table}\b", sql):
                    continue
                plan = translate(name, sql, event)
                row = found.setdefault(
                    name,
                    dict(
                        sql=sql,
                        plan=plan,
                        args=event["bindings"],
                        id=event["id"],
                        claim=target.claim,
                        records=[],
                    ),
                )
                if row["sql"] != sql:
                    raise ValueError(f"{target.claim} {name} SQLが一意でありません")
                row["records"].append([number, index])
                break
            else:
                excluded.setdefault(route, set()).add(event["id"])
    for name, target in TARGETS.items():
        if name not in found:
            raise ValueError(f"{target.claim} {name} 対象の発行SQLがありません")
    return found, {k: sorted(v) for k, v in sorted(excluded.items())}
