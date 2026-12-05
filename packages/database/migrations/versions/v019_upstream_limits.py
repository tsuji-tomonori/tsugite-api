"""商品と環境ごとの共有送信枠を追加する。"""

import sqlalchemy as sa
from alembic import op

revision = "019"
down_revision = "018"


def upgrade():
    op.create_table(
        "upstream_limits",
        sa.Column("asset_id", sa.String(32), primary_key=True),
        sa.Column("environment", sa.String(16), primary_key=True),
        sa.Column("rate", sa.Integer(), nullable=False),
        sa.Column("burst", sa.Integer(), nullable=False),
        sa.Column("scheduled_us", sa.BigInteger(), nullable=False),
        if_not_exists=True,
    )


def downgrade():
    op.drop_table("upstream_limits", if_exists=True)
