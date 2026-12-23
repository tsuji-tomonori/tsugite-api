"""商品版・提供環境・共有利用プロジェクト・本人の許可操作を保存する。"""

import sqlalchemy as sa
from alembic import op
from tsugite_db.migration_indexes import ensure_dsql_index

revision = "028"
down_revision = "027"

INDEXES = (
    ("ix_scoped_operation_rules_asset_subject", ("asset_id", "subject")),
    ("ix_scoped_operation_rules_project", ("project",)),
)


def upgrade() -> None:
    op.create_table(
        "scoped_operation_rules",
        sa.Column("asset_id", sa.String(32), primary_key=True),
        sa.Column("environment", sa.String(16), primary_key=True),
        sa.Column("project", sa.String(64), primary_key=True),
        sa.Column("subject", sa.String(180), primary_key=True),
        sa.Column("ops", sa.Text(), nullable=False),
        sa.Column("revision", sa.Integer(), nullable=False),
        if_not_exists=True,
    )
    connection = op.get_bind()
    for name, columns in INDEXES:
        if connection.dialect.name == "auroradsql":
            ensure_dsql_index(connection, name, "scoped_operation_rules", columns)
        else:
            op.create_index(name, "scoped_operation_rules", list(columns), if_not_exists=True)


def downgrade() -> None:
    connection = op.get_bind()
    if connection.exec_driver_sql("SELECT 1 FROM scoped_operation_rules LIMIT 1").scalar():
        raise RuntimeError("適用中の操作制限があるため、この移行は取り消せません。")
    op.drop_table("scoped_operation_rules", if_exists=True)
