"""実行SQLから得た比較式・射影・代入をLean式にし、業務上の操作結果と照合する。"""

from tests.formal.proofs.sql_input import ACCESS, ROSTER, RULES, TARGETS, WRITES
from tests.formal.proofs.verify import HERE

# 変換対象の列とDBの型・NULL可能性を手書きの業務モデルと突き合わせる。
ROW_TYPES = {
    ACCESS.name: ("RightRow", "a"),
    RULES.name: ("RuleRow", "s"),
    ROSTER.name: ("DirectoryRow", "d"),
}
# SQLAlchemyの順序で渡す値。業務側には次版や承認済み等の判断結果を渡さない。
BINDINGS = {
    "lookup": ("key",),
    "holders": ("asset", "env", "approved"),
    "rules": ("asset", "user", "project", "approved"),
    "revoke": ("revokedStatus", "version + 1", "key", "version"),
    "admins": ("units", "version + 1", "adminKey", "version"),
}
SELECTIONS = {
    "lookup": ("(key : String)", "rights.filter (fun a => decide (a.id = key))"),
    "holders": ("(asset env approved : String)", "holders rights asset env approved"),
    "rules": (
        "(rules : List RuleRow) (asset user project approved : String)",
        "visibleRules rules rights asset user project approved",
    ),
}


def field(reference):
    name, column = reference.split(".")
    return ROW_TYPES[name][1] + "." + column


def expression(name, plan):
    values = BINDINGS[name]
    clauses = []
    for _, left, right in plan["conditions"]:
        if isinstance(right, int):
            value = values[right]
        else:
            value = "none" if right is None else field(right)
        clauses.append(f"{field(left)} = {value}")
    kind, alias = ROW_TYPES[plan["table"]]
    predicate = f"(fun {alias if name in WRITES else 'a'} => decide ({' ∧ '.join(clauses)}))"
    if name in WRITES:
        rows, argument, expected = (
            ("rights", "key revokedStatus", "revoked")
            if name == "revoke"
            else ("tree", "units adminKey", "replaced")
        )
        updates = ", ".join(f"{col} := {values[n]}" for col, n in plan["assignments"].items())
        actual = f"updateRows {rows} {kind}.id {predicate} (fun {alias} => {{{alias} with {updates}}})"
        goal = (
            f"∀ ({rows} : List {kind}) ({argument} : String) (version : Int),\n"
            f"    {actual} = {expected} {rows} {argument} version ∧\n"
            f"    ((∀ r ∈ {rows}, {predicate} r = false) → {actual} = ⟨[], 0, {rows}⟩)"
        )
        proof = (
            f"intro {rows} {argument} version\n  constructor\n"
            f"  · simp only [updateRows, {expected}, List.length_map]\n"
            f"  · exact unchanged {rows} {kind}.id {predicate} _"
        )
    else:
        arguments, expected = SELECTIONS[name]
        columns = ", ".join(field(ref) for ref in plan["fields"])
        projection = f"({columns})" if name == "holders" else f"(⟨{columns}⟩ : {kind})"
        actual = (
            f"(rights.filter {predicate}).map (fun {'_' if name == 'rules' else 'a'} => {projection})"
        )
        if name == "rules":
            actual = f"rules.flatMap (fun s => {actual})"
        goal = f"∀ (rights : List RightRow) {arguments},\n    {actual} = {expected}"
        proof = (
            "intro rights key\n  exact List.map_id _"
            if name == "lookup"
            else "intro rights\n  intros\n  rfl"
        )
    return goal, proof


def module(inputs):
    base = (HERE / "SqlSpec.lean").read_text()
    for table in (ACCESS, RULES, ROSTER):
        name, _ = ROW_TYPES[table.name]
        fields = []
        for column in table.c:
            kind = {str: "String", int: "Int"}[column.type.python_type]
            fields.append(f"  {column.name} : {'Option ' if column.nullable else ''}{kind}")
        block = "structure " + name + " where\n" + "\n".join(fields) + "\n\n"
        if block not in base:
            raise ValueError(f"{table.name} SQLとLeanの列または型が一致しません")
    code = [base, "namespace Tsugite"]
    goals = {}
    for name, target in TARGETS.items():
        row = inputs[name]
        goal, proof = expression(name, row["plan"])
        label, theorem = "Sql" + name.title(), "sql" + name.title()
        goals[theorem] = (label, target.claim)
        code.append(
            f"-- {target.claim} SQL {row['id']}\ndef {label} : Prop :=\n  {goal}\n\ntheorem {theorem} : {label} := by\n  {proof}"
        )
    code.append("end Tsugite\n")
    return "\n\n".join(code), goals
