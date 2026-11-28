"""カタログ掲載APIに分類タグの保存欄を追加する。"""

import sqlalchemy as sa
from alembic import op
from tsugite_db.migration_columns import column_names

revision = "014"
down_revision = "013"


def upgrade() -> None:
    if "tags" not in column_names(op.get_bind(), "assets"):
        op.add_column("assets", sa.Column("tags", sa.Text(), nullable=True))


def downgrade() -> None:
    op.drop_column("assets", "tags")
