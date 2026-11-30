"""行を識別するキー、繰り返し列と、関連テーブルの部分関数従属を検査する。"""

import re
from collections import defaultdict

from sqlalchemy import Column, Integer, MetaData, String, Table, UniqueConstraint
from tsugite_db.design_names import design_tables

# 同じ業務上の組み合わせから複数行が生じてはいけない。
ROW_KEYS = {
    "affiliations": {"subject", "unit_id"},
    "notice_reads": {"notice_id", "subject"},
    "invocation_units": {"request_id", "unit_id"},
    "spec_releases": {"asset_id", "number"},
}
# 利用者だけで決まる現在のプロフィールを、所属や既読ごとに重複保持しない。
PROFILE_FIELDS = {"username", "full_name", "display_name", "email"}


def relational_errors(table):
    primary = set(table.primary_key.columns.keys())
    if not primary or any(table.c[key].nullable for key in primary):
        yield f"{table.name}: NULLを許さない主キーが必要です"
    numbered = defaultdict(list)
    for column in table.c:
        if match := re.fullmatch(r"(.+?)_?([0-9]+)", column.name):
            numbered[match[1]].append(column.name)
    for names in numbered.values():
        if len(names) > 1:
            yield f"{table.name}: 繰り返し列 {', '.join(names)}"
    if grain := ROW_KEYS.get(table.name):
        keys = [primary] + [
            set(c.columns.keys()) for c in table.constraints if isinstance(c, UniqueConstraint)
        ]
        keys.extend(
            set(index.columns.keys())
            for index in table.indexes
            if index.unique
            and all(isinstance(expr, Column) for expr in index.expressions)
            and not any(key.endswith("_where") for key in index.dialect_kwargs)
        )
        if (
            grain not in keys
            or not grain <= set(table.c.keys())
            or any(table.c[key].nullable for key in grain)
        ):
            yield f"{table.name}: 業務キー {sorted(grain)} の一意性を保証してください"
    if table.name in {"affiliations", "notice_reads"}:
        for name in sorted(PROFILE_FIELDS.intersection(table.c.keys())):
            yield f"{table.name}.{name}: 利用者だけで決まる属性は利用者側に保存してください"


def test_tables_preserve_relational_keys():
    """登録済みの全表で主キーと繰り返し列を調べ、所属・既読・集計・公開版の業務キーを照合する。"""
    errors = [error for table, _ in design_tables() for error in relational_errors(table)]
    assert not errors, "\n".join(errors)


def test_relational_rules_detect_redundancy():
    """代理キーだけでは関係の重複を許すこと、連番列と利用者属性の転記を検出できることを確認する。"""
    table = Table(
        "affiliations",
        MetaData(),
        Column("id", Integer, primary_key=True),
        Column("subject", String, nullable=False),
        Column("unit_id", String, nullable=False),
        Column("tag1", String),
        Column("tag2", String),
        Column("email", String),
    )
    errors = list(relational_errors(table))
    assert any("業務キー" in e for e in errors)
    assert any("繰り返し列 tag1, tag2" in e for e in errors)
    assert any("affiliations.email" in e for e in errors)
    table.append_constraint(UniqueConstraint("subject", "unit_id"))
    assert not any("業務キー" in e for e in relational_errors(table))
