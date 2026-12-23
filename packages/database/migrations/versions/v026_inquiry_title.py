"""問い合わせ本文と独立して任意の件名を保存する。"""

import sqlalchemy as sa
from alembic import op
from tsugite_db.migration_columns import column_names

revision = "026"
down_revision = "025"


def upgrade() -> None:
    conn = op.get_bind()
    if "title" not in column_names(conn, "inquiries"):
        op.add_column("inquiries", sa.Column("title", sa.String(120), nullable=True))


def downgrade() -> None:
    conn = op.get_bind()
    if "title" not in column_names(conn, "inquiries"):
        return
    inquiry = sa.table("inquiries", sa.column("title", sa.String(120)))
    if conn.scalar(
        sa.select(sa.literal(1)).select_from(inquiry).where(inquiry.c.title.is_not(None)).limit(1)
    ):
        raise RuntimeError("件名を保存した問い合わせがあるため、この移行は取り消せません。")
    op.drop_column("inquiries", "title")
