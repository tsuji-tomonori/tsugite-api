"""既存の監査履歴を変えずに、停止理由の限定閲覧用の表を追加する。"""

import sqlalchemy as sa
from alembic import op

revision = "022"
down_revision = "021"


def upgrade() -> None:
    op.create_table(
        "stop_reasons",
        sa.Column("kind", sa.String(8), primary_key=True),
        sa.Column("target", sa.String(64), primary_key=True),
        sa.Column("request_id", sa.String(40), primary_key=True),
        sa.Column("reason", sa.String(500), nullable=True),
        if_not_exists=True,
    )


def downgrade() -> None:
    conn = op.get_bind()
    if conn.exec_driver_sql("SELECT 1 FROM stop_reasons LIMIT 1").scalar() is not None:
        raise RuntimeError("記録済みの停止理由があるため、この移行は取り消せません。")
    op.drop_table("stop_reasons", if_exists=True)
