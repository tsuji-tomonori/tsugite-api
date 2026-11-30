"""検証用の一時スキーマを作成して終了時に削除する。"""

from contextlib import contextmanager
from uuid import uuid4

import sqlalchemy as sa


@contextmanager
def isolated_url(url):
    if not url.startswith("postgresql"):
        yield url
        return
    admin = sa.create_engine(url)
    name = "table_test_" + uuid4().hex
    try:
        with admin.begin() as conn:
            conn.execute(sa.schema.CreateSchema(name))
        isolated = sa.make_url(url).update_query_dict({"options": f"-csearch_path={name}"})
        yield isolated.render_as_string(hide_password=False)
    finally:
        with admin.begin() as conn:
            conn.execute(sa.schema.DropSchema(name, cascade=True, if_exists=True))
        admin.dispose()
