"""新たな回答が利用者の確認を待っているかを保存する。"""

import sqlalchemy as sa
from alembic import op
from tsugite_db.migration_columns import column_names

revision = "017"
down_revision = "016"


def upgrade() -> None:
    if "awaiting_confirmation" not in column_names(op.get_bind(), "inquiries"):
        op.add_column("inquiries", sa.Column("awaiting_confirmation", sa.Boolean(), nullable=True))


def downgrade() -> None:
    op.drop_column("inquiries", "awaiting_confirmation")
