"""途中承認の申請と次の担当を判断時点で保存する。"""

import sqlalchemy as sa
from alembic import op
from tsugite_db.migration_columns import column_names

revision = "025"
down_revision = "024"

COLUMNS = (
    ("review_applicant", sa.String(180)),
    ("review_purpose", sa.Text()),
    ("review_scope", sa.String(16)),
    ("review_next_stage", sa.String(80)),
)


def upgrade() -> None:
    conn = op.get_bind()
    current = column_names(conn, "audit_events")
    for name, type_ in COLUMNS:
        if name not in current:
            op.add_column("audit_events", sa.Column(name, type_, nullable=True))


def downgrade() -> None:
    conn = op.get_bind()
    current = column_names(conn, "audit_events")
    columns = [sa.column(name, type_) for name, type_ in COLUMNS if name in current]
    if not columns:
        return
    model = sa.table("audit_events", *columns)
    query = (
        sa.select(sa.literal(1))
        .select_from(model)
        .where(sa.or_(*(column.is_not(None) for column in columns)))
    )
    if conn.scalar(query.limit(1)) is not None:
        raise RuntimeError("途中承認の記録があるため、この移行は取り消せません。")
    for column in reversed(columns):
        op.drop_column("audit_events", column.name)
