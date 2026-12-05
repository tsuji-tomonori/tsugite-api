"""並行版をまとめる商品識別子と、環境ごとの終了予定を保存する。"""

import sqlalchemy as sa
from alembic import op
from tsugite_db.migration_columns import column_names

revision = "021"
down_revision = "020"


def upgrade() -> None:
    existing = column_names(op.get_bind(), "assets")
    if "version_root" not in existing:
        op.add_column("assets", sa.Column("version_root", sa.String(32), nullable=True))
    if "retirements" not in existing:
        op.add_column("assets", sa.Column("retirements", sa.Text(), nullable=True))


def downgrade() -> None:
    op.drop_column("assets", "retirements")
    op.drop_column("assets", "version_root")
