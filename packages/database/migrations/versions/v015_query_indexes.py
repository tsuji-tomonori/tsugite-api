"""検索に使用する列と並び順に合わせて二次索引を追加する。"""

from alembic import op
from tsugite_db.migration_indexes import ensure_dsql_index

revision = "015"
down_revision = "014"

INDEXES = (
    ("ix_portal_members_username", "portal_members", ("username",)),
    (
        "ix_invocation_units_unit_id_request_id",
        "invocation_units",
        (
            "unit_id",
            "request_id",
        ),
    ),
    ("ix_invocation_logs_at", "invocation_logs", ("at",)),
    (
        "ix_invocation_logs_actor_at_request_id",
        "invocation_logs",
        (
            "actor",
            "at",
            "request_id",
        ),
    ),
    ("ix_audit_events_request_id", "audit_events", ("request_id",)),
    (
        "ix_audit_events_asset_id_at_id",
        "audit_events",
        (
            "asset_id",
            "at",
            "id",
        ),
    ),
    (
        "ix_audit_events_at_id",
        "audit_events",
        (
            "at",
            "id",
        ),
    ),
    (
        "ix_access_rights_project_status",
        "access_rights",
        (
            "project",
            "status",
        ),
    ),
    (
        "ix_access_rights_asset_id_status",
        "access_rights",
        (
            "asset_id",
            "status",
        ),
    ),
    ("ix_notices_project", "notices", ("project",)),
    ("ix_notices_sender", "notices", ("sender",)),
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
