"""ポータルの利用状況を記録する表と期間検索用の索引を追加する。"""

import sqlalchemy as sa
from alembic import op
from tsugite_db.migration_indexes import ensure_dsql_index

revision = "016"
down_revision = "015"


def upgrade():
    op.create_table(
        "catalog_activity",
        sa.Column("id", sa.String(64), primary_key=True),
        sa.Column("at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("subject", sa.String(180), nullable=False),
        sa.Column("kind", sa.String(12), nullable=False),
        sa.Column("asset_id", sa.String(32), nullable=False),
        sa.Column("projects", sa.Text(), nullable=False),
        sa.Column("units", sa.Text(), nullable=False),
        sa.Column("question", sa.Text(), nullable=False),
        if_not_exists=True,
    )
    name = "ix_catalog_activity_at"
    if op.get_bind().dialect.name == "auroradsql":
        ensure_dsql_index(op.get_bind(), name, "catalog_activity", ("at",))
    else:
        op.create_index(name, "catalog_activity", ["at"], if_not_exists=True)


def downgrade():
    op.drop_table("catalog_activity", if_exists=True)
