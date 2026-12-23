"""実行に使った公開OpenAPI仕様のバージョンを記録する。"""

import sqlalchemy as sa
from alembic import op
from tsugite_db.migration_columns import column_names

revision = "024"
down_revision = "023"


def upgrade() -> None:
    conn = op.get_bind()
    if "spec_api_version" not in column_names(conn, "invocation_logs"):
        op.add_column("invocation_logs", sa.Column("spec_api_version", sa.Text(), nullable=True))


def downgrade() -> None:
    conn = op.get_bind()
    if "spec_api_version" not in column_names(conn, "invocation_logs"):
        return
    if (
        conn.exec_driver_sql(
            "SELECT 1 FROM invocation_logs WHERE spec_api_version IS NOT NULL LIMIT 1"
        ).scalar()
        is not None
    ):
        raise RuntimeError("実行時の仕様バージョンが記録されているため、移行を取り消せません。")
    op.drop_column("invocation_logs", "spec_api_version")
