"""転送を確定した時点の公開版と利用承認を、監査のために保存する。"""

import sqlalchemy as sa
from alembic import op
from tsugite_db.migration_columns import column_names

revision = "023"
down_revision = "022"

COLUMNS = {
    "access_rights": (
        ("approval_basis", sa.String(16)),
        ("approval_request_id", sa.String(64)),
        ("approval_revision", sa.Integer()),
    ),
    "invocation_logs": (
        ("spec_release_number", sa.Integer()),
        ("approval_basis", sa.String(16)),
        ("approval_request_id", sa.String(64)),
    ),
}


def upgrade() -> None:
    conn = op.get_bind()
    for table, fields in COLUMNS.items():
        current = column_names(conn, table)
        for name, type_ in fields:
            if name not in current:
                op.add_column(table, sa.Column(name, type_, nullable=True))


def downgrade() -> None:
    conn = op.get_bind()
    remaining = {
        table: tuple((name, type_) for name, type_ in fields if name in column_names(conn, table))
        for table, fields in COLUMNS.items()
    }
    for table, fields in remaining.items():
        if not fields:
            continue
        model = sa.table(table, *(sa.column(name, type_) for name, type_ in fields))
        data = (
            sa.select(sa.literal(1))
            .select_from(model)
            .where(sa.or_(*(column.is_not(None) for column in model.c)))
        )
        if conn.scalar(data.limit(1)) is not None:
            raise RuntimeError("実行時の公開版と利用承認の記録があるため、この移行は取り消せません。")
    for table, fields in remaining.items():
        for name, _ in reversed(fields):
            op.drop_column(table, name)
