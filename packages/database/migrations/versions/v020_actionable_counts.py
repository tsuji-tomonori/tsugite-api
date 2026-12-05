"""要対応件数を未処理の候補に絞って集計するための索引を作る。"""

from alembic import op
from tsugite_db.migration_indexes import ensure_dsql_index

revision = "020"
down_revision = "019"

INDEXES = (
    ("ix_access_rights_status_asset_id", "access_rights", ("status", "asset_id")),
    ("ix_assets_published_removed_at", "assets", ("published", "removed_at")),
    ("ix_inquiries_subject_awaiting_confirmation", "inquiries", ("subject", "awaiting_confirmation")),
    ("ix_inquiries_answered_at_id", "inquiries", ("answered_at", "id")),
)


def upgrade() -> None:
    connection = op.get_bind()
    for name, table, columns in INDEXES:
        if connection.dialect.name == "auroradsql":
            ensure_dsql_index(connection, name, table, columns)
        else:
            op.create_index(name, table, list(columns), if_not_exists=True)


def downgrade() -> None:
    for name, table, _ in reversed(INDEXES):
        op.drop_index(name, table_name=table, if_exists=True)
