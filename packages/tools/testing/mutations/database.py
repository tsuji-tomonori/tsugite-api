"""データベースの変異ケースを定義する。"""

from ._case import Mutation

MUTATIONS = (
    Mutation(
        "recovery",
        "問い合わせ回答の版による排他制御を外す",
        "packages/database/src/tsugite_db/models/inquiries.py",
        '{"version_id_col": revision}',
        "{}",
        "tests/recovery/test_inquiries.py::test_concurrent_replies[different]",
    ),
    Mutation(
        "recovery",
        "同じ版への二つの利用承認を競合として検出しない",
        "packages/database/src/tsugite_db/models/access_rights.py",
        '{"version_id_col": revision}',
        "{}",
        "tests/recovery/test_writes.py::test_review_race[usage]",
    ),
    Mutation(
        "table-migration",
        "既存の認証情報の発行時刻を移行時に補填しない",
        "packages/database/migrations/versions/v005_credentials.py",
        "UPDATE api_keys SET created = :stamp WHERE created IS NULL",
        "UPDATE api_keys SET created = :stamp WHERE created IS NOT NULL",
        "packages/database/tests/test_table_migrations.py::test_each_revision_preserves_data_and_restores_schema",
    ),
    Mutation(
        "table-migration",
        "呼び出し名の一意制約を外す",
        "packages/database/migrations/versions/v010_asset_routes.py",
        'sa.Column("slug", sa.String(63), nullable=False, unique=True)',
        'sa.Column("slug", sa.String(63), nullable=False)',
        "packages/database/tests/test_table_migrations.py::test_migrated_tables_match_quint",
    ),
    Mutation(
        "database",
        "公開履歴テーブルのモデル登録を外す",
        "packages/database/src/tsugite_db/models/__init__.py",
        "from .spec_releases import SpecRelease as SpecRelease",
        "",
        "tests/architecture/database/test_persistence.py::test_model_files_match_registered_tables",
    ),
    Mutation(
        "api-slug",
        "DBでAPI識別名の重複を許す",
        "packages/database/migrations/versions/v010_asset_routes.py",
        'sa.Column("slug", sa.String(63), nullable=False, unique=True)',
        'sa.Column("slug", sa.String(63), nullable=False)',
        "packages/database/tests/test_migrations.py::test_schema_matches_models_and_replays",
    ),
    Mutation(
        "backend",
        "設計項目の直前の和名コメントを読み飛ばす",
        "packages/database/src/tsugite_db/source_docs.py",
        "self.comments.get(node.lineno - 1",
        "self.comments.get(node.lineno - 2",
        "tests/architecture/tools/test_design_sources.py::"
        "test_schema_field_uses_only_the_comment_on_its_declaration",
    ),
    Mutation(
        "backend",
        "Aurora DSQLの接続をシステムCA参照に戻す",
        "packages/database/src/tsugite_db/session.py",
        "sslrootcert=certifi.where(),",
        'sslrootcert="system",',
        "packages/database/tests/test_session.py::test_dsql_uses_a_bundled_ca_for_full_tls_verification",
    ),
    Mutation(
        "backend",
        "Aurora DSQLの接続でホスト名を検証しない",
        "packages/database/src/tsugite_db/session.py",
        'sslmode="verify-full",',
        'sslmode="require",',
        "packages/database/tests/test_session.py::test_dsql_uses_a_bundled_ca_for_full_tls_verification",
    ),
    Mutation(
        "backend",
        "Aurora DSQLのマイグレーションで方言のカラム取得に戻す",
        "packages/database/src/tsugite_db/migration_columns.py",
        'connection.dialect.name != "auroradsql"',
        'connection.dialect.name == "auroradsql"',
        "packages/database/tests/test_migration_columns.py::"
        "test_dsql_column_names_use_the_system_catalog",
    ),
)
