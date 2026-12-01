"""カタログ掲載APIに自動分類の識別欄を追加する。"""

import sqlalchemy as sa
from alembic import op
from tsugite_db.migration_columns import column_names

revision = "016"
down_revision = "015"


def upgrade() -> None:
    if "auto_classified" not in column_names(op.get_bind(), "assets"):
        op.add_column("assets", sa.Column("auto_classified", sa.Boolean(), nullable=True))


def downgrade() -> None:
    op.drop_column("assets", "auto_classified")
