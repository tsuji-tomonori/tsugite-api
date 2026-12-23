"""提供元へ明示共有した問い合わせを独立した表に保存する。"""

import sqlalchemy as sa
from alembic import op
from tsugite_db.migration_indexes import ensure_dsql_index

revision = "027"
down_revision = "026"


def upgrade() -> None:
    op.create_table(
        "provider_inquiries",
        sa.Column("id", sa.String(32), primary_key=True),
        sa.Column("requester", sa.String(180), nullable=False),
        sa.Column("asset_id", sa.String(32), nullable=False),
        sa.Column("owner", sa.String(64), nullable=False),
        sa.Column("asset_name", sa.String(120), nullable=False),
        sa.Column("title", sa.String(120), nullable=False),
        sa.Column("question", sa.Text(), nullable=False),
        sa.Column("assignee", sa.String(180)),
        sa.Column("answer", sa.Text()),
        sa.Column("at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("answered_at", sa.DateTime(timezone=True)),
        sa.Column("confirmed", sa.Boolean(), nullable=False),
        sa.Column("revision", sa.Integer(), nullable=False),
        if_not_exists=True,
    )
    connection = op.get_bind()
    for name, columns in (
        ("ix_provider_inquiries_requester_at_id", ["requester", "at", "id"]),
        ("ix_provider_inquiries_assignee_at_id", ["assignee", "at", "id"]),
        ("ix_provider_inquiries_asset_owner", ["asset_id", "owner"]),
        ("ix_provider_inquiries_at_id", ["at", "id"]),
    ):
        if connection.dialect.name == "auroradsql":
            ensure_dsql_index(connection, name, "provider_inquiries", tuple(columns))
        else:
            op.create_index(name, "provider_inquiries", columns, if_not_exists=True)


def downgrade() -> None:
    if op.get_bind().exec_driver_sql("SELECT 1 FROM provider_inquiries LIMIT 1").scalar() is not None:
        raise RuntimeError("保存済みの提供元への問い合わせがあるため、この移行は取り消せません。")
    op.drop_table("provider_inquiries", if_exists=True)
