"""商品別の見本データを読み取り専用のSQLiteで参照する。"""

import sqlite3
from functools import cached_property

from fastapi import HTTPException
from pydantic import BaseModel


class SampleDatabase:
    def __init__(self, schema: str, rows: list[tuple]):
        self.schema = schema
        self.rows = rows

    @cached_property
    def connection(self):
        db = sqlite3.connect(":memory:", check_same_thread=False)
        db.row_factory = sqlite3.Row
        db.execute(self.schema)
        placeholders = ", ".join("?" for _ in self.rows[0])
        # 展開するのは列数分の ? だけで、値は別引数でバインドする。
        db.executemany(f"INSERT INTO records VALUES ({placeholders})", self.rows)  # noqa: S608
        db.commit()
        db.execute("PRAGMA query_only = ON")
        return db

    def all[T: BaseModel](self, model: type[T], query: str, *params: object) -> list[T]:
        return [model.model_validate(dict(row)) for row in self.connection.execute(query, params)]

    def one[T: BaseModel](self, model: type[T], query: str, *params: object) -> T:
        row = self.connection.execute(query, params).fetchone()
        if row is None:
            raise HTTPException(404, "該当するデータがありません")
        return model.model_validate(dict(row))
