"""配備が中断された場合も既存の構築ジョブを再利用し、有効になった索引だけを受け入れる。"""

from time import monotonic, sleep

from sqlalchemy import Connection, text


def ensure_dsql_index(connection: Connection, name: str, table: str, columns: tuple[str, ...]) -> None:
    state = text(
        "SELECT i.indisvalid FROM pg_catalog.pg_index i "
        "JOIN pg_catalog.pg_class c ON c.oid = i.indexrelid "
        "JOIN pg_catalog.pg_namespace n ON n.oid = c.relnamespace "
        "WHERE n.nspname = 'public' AND c.relname = :name"
    )
    jobs = text(
        "SELECT status FROM sys.jobs WHERE object_name = :object_name "
        "AND job_type = 'INDEX_BUILD' ORDER BY start_time DESC LIMIT 1"
    )
    valid = connection.scalar(state, {"name": name})
    if valid:
        return
    if valid is False:
        status = connection.scalar(jobs, {"object_name": f"public.{name}"})
        if status in (None, "failed") and connection.scalar(state, {"name": name}) is False:
            connection.exec_driver_sql(f'DROP INDEX IF EXISTS "{name}"')
            valid = None
    if valid is None:
        fields = ", ".join(f'"{column}"' for column in columns)
        connection.exec_driver_sql(f'CREATE INDEX ASYNC IF NOT EXISTS "{name}" ON "{table}" ({fields})')
    deadline = monotonic() + 720
    while not connection.scalar(state, {"name": name}):
        status = connection.scalar(jobs, {"object_name": f"public.{name}"})
        if status == "failed" or monotonic() >= deadline:
            raise RuntimeError(f"索引 {name} の構築を確認できません: {status}")
        sleep(2)
