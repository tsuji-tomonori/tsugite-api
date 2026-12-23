"""利用件数ルールの世代と、実際の到達・拒否を記録する。"""

import sqlalchemy as sa
from alembic import op
from tsugite_db.migration_columns import column_names
from tsugite_db.migration_indexes import ensure_dsql_index

revision = "029"
down_revision = "028"

INDEX = "ix_invocation_logs_period_rejection_ref"

COLUMNS = (
    ("observation_generation", sa.String(32)),
    ("trigger_request_id", sa.String(64)),
    ("trigger_window", sa.Integer()),
)


def upgrade() -> None:
    conn = op.get_bind()
    existing = column_names(conn, "alert_rules")
    for name, type_ in COLUMNS:
        if name not in existing:
            op.add_column("alert_rules", sa.Column(name, type_, nullable=True))
    if "period_rejection_ref" not in column_names(conn, "invocation_logs"):
        op.add_column("invocation_logs", sa.Column("period_rejection_ref", sa.String(64), nullable=True))
    if conn.dialect.name == "auroradsql":
        ensure_dsql_index(conn, INDEX, "invocation_logs", ("period_rejection_ref",))
    else:
        op.create_index(INDEX, "invocation_logs", ["period_rejection_ref"], if_not_exists=True)


def downgrade() -> None:
    conn = op.get_bind()
    current = column_names(conn, "alert_rules")
    columns = [sa.column(name, type_) for name, type_ in COLUMNS if name in current]
    if not columns:
        return
    model = sa.table("alert_rules", *columns)
    observed = [column.is_not(None) for column in columns if column.name != "observation_generation"]
    if observed and conn.scalar(
        sa.select(sa.literal(1)).select_from(model).where(sa.or_(*observed)).limit(1)
    ):
        raise RuntimeError("上限の観測記録があるため、この移行は取り消せません。")
    if "period_rejection_ref" in column_names(conn, "invocation_logs"):
        if (
            conn.exec_driver_sql(
                "SELECT 1 FROM invocation_logs WHERE period_rejection_ref IS NOT NULL LIMIT 1"
            ).scalar()
            is not None
        ):
            raise RuntimeError("上限の拒否記録があるため、この移行は取り消せません。")
        op.drop_index(INDEX, table_name="invocation_logs", if_exists=True)
        op.drop_column("invocation_logs", "period_rejection_ref")
    for column in reversed(columns):
        op.drop_column("alert_rules", column.name)
