"""各版の文ごとに自動確定した直前直後を切断し、再開・退避からの復元・競合を照合する。"""

import json
import re
from concurrent.futures import ProcessPoolExecutor
from contextlib import ExitStack, contextmanager
from dataclasses import replace
from multiprocessing import get_context
from unittest.mock import patch

import sqlalchemy as sa
from alembic import command
from alembic.config import Config
from alembic.script import ScriptDirectory
from alembic.util import CommandError

from tests.support.migration_report import recovery_class
from tests.support.migration_state import VERSION, Backup, read, seed, snapshot, verify_state

STAMP = 1_700_000_000
CONFIG = "packages/database/alembic.ini"


class Interrupted(RuntimeError):
    """指定した文の直前または直後で接続を終了する。"""


def classify(statement):
    sql = " ".join(statement.split())
    if sql.startswith(("SELECT ", "PRAGMA ", "SHOW ", "BEGIN", "COMMIT")):
        return None
    if re.match(r"^(?:INSERT INTO|DELETE FROM|UPDATE) alembic_version\b", sql):
        return "版記録"
    if re.fullmatch(
        r"UPDATE api_keys SET created = (?:\?|\%\(stamp\)s(?:::\w+)?) WHERE created IS NULL", sql
    ):
        return "発行時刻を未設定の行だけに補填"
    if re.match(r"^(?:CREATE|DROP) (?:UNIQUE )?INDEX ", sql):
        return sql
    if re.match(r"^ALTER TABLE \w+ (?:ADD|DROP) COLUMN ", sql):
        return sql
    if re.match(r"^(?:CREATE|DROP) TABLE ", sql):
        return sql.partition(" (")[0]
    raise ValueError(f"移行処理を分類できません {sql.split()[0]}")


@contextmanager
def hooks(db, **listeners):
    with ExitStack() as stack:
        for event, callback in listeners.items():
            sa.event.listen(db, event, callback)
            stack.callback(sa.event.remove, db, event, callback)
        yield


def migrate(db, direction, target, stamp=STAMP):
    with patch("tsugite_db.session.engine", return_value=db), patch("time.time", return_value=stamp):
        if direction == "bootstrap":
            command.ensure_version(Config(CONFIG))
        elif direction == "upgrade":
            command.upgrade(Config(CONFIG), target)
        else:
            command.downgrade(Config(CONFIG), target)


def reference(db, direction, target):
    points = []

    def after(conn, cursor, statement, parameters, context, many):
        if name := classify(statement):
            points.append((name, snapshot(conn)))

    with hooks(db, after_cursor_execute=after):
        migrate(db, direction, target)
    if [i for i, (name, _) in enumerate(points) if name == "版記録"] != [len(points) - 1]:
        raise ValueError(f"{target}: 版記録が最後の一件ではありません")
    return points


def interrupt(db, direction, target, points, position, edge):
    index = 0

    def stop(conn, cursor, statement, parameters, context, many):
        nonlocal index
        if name := classify(statement):
            if name != points[index][0]:
                raise ValueError(f"{target}: 中断位置の文が単独実行と異なります")
            if index == position:
                raise Interrupted
            index += 1

    with hooks(db, **{edge + "_cursor_execute": stop}):
        try:
            migrate(db, direction, target)
        except Interrupted:
            db.dispose()
            return read(db)
    raise ValueError(f"{target}: 指定した停止位置に到達しません")


def partial_backfill(db, expected):
    """既に補填した一行とNULLの二行を混在させ、次の起動で既存時刻を上書きできなくする。"""
    stamp = STAMP - 60
    key = expected.rows["api_keys"][0]["id"]
    with db.begin() as conn:
        result = conn.execute(
            sa.text("UPDATE api_keys SET created = :stamp WHERE id = :id AND created IS NULL"),
            {"stamp": stamp, "id": key},
        )
        if result.rowcount != 1:
            raise ValueError("一部の認証情報だけを補填できません")
    rows = [{**row, "created": stamp} if row["id"] == key else row for row in expected.rows["api_keys"]]
    rows.sort(key=lambda r: json.dumps(r, sort_keys=True, default=str))
    return replace(expected, rows={**expected.rows, "api_keys": rows})


def check_final(db, direction, target, expected):
    actual = read(db)
    verify_state(actual, expected, f"{direction} {target} 再開直後")

    def unchanged(conn, cursor, statement, parameters, context, many):
        if classify(statement):
            raise ValueError(f"{target}: 再適用でDDLまたは書込みが発生しました")

    with hooks(db, before_cursor_execute=unchanged):
        migrate(db, direction, target, STAMP + 100)
    reapplied = read(db)
    verify_state(reapplied, expected, f"{direction} {target} 再適用後")
    return actual.digest(), reapplied.digest()


def difference(previous, current):
    fields = set(previous.rows) | set(current.rows)
    return {
        "columns": [list(key[:2]) for key in sorted(set(previous.columns) ^ set(current.columns))],
        "indexes": sorted({row[1] for row in set(previous.indexes) ^ set(current.indexes)}),
        "rows": {
            name: [len(previous.rows.get(name, ())), len(current.rows.get(name, ()))]
            for name in sorted(fields)
            if previous.rows.get(name) != current.rows.get(name)
        },
    }


def replay(backup, direction, target, points, position, edge):
    command_name = points[position][0]
    finished = position + int(edge == "after")
    old = backup.state
    expected = points[-1][1]
    expected_partial = points[finished - 1][1] if finished else old
    action = "同じ版へ再開"
    with backup.restore() as db:
        verify_state(read(db), old, "中断前の退避復元")
        actual = interrupt(db, direction, target, points, position, edge)
        verify_state(actual, expected_partial, f"{target} {command_name} {edge}")
        if finished < len(points) and actual.version != old.version:
            raise ValueError(f"{target}: 不完全な状態で版だけが進みました")
        if finished == len(points):
            action = "確定確認後の再適用"
            observed, reapplied = check_final(db, direction, target, expected)
        elif direction == "downgrade" and finished:
            # 削除済みの列に同じDROPを再発行しない。退避を別の領域へ戻し、初めから取り消す。
            action = "退避から別DBへ復元した後に取消"
            with backup.restore() as restored:
                verify_state(read(restored), old, "部分取消の退避復元")
                migrate(restored, direction, target)
                observed, reapplied = check_final(restored, direction, target, expected)
        else:
            if command_name.startswith("発行時刻") and edge == "before":
                expected = partial_backfill(db, expected)
                action = "一行補填済みから未設定行だけ再開"
            completed_fill = any(step.startswith("発行時刻") for step, _ in points[:finished])
            migrate(db, direction, target, STAMP + 30 if completed_fill else STAMP)
            observed, reapplied = check_final(db, direction, target, expected)
    return {
        "position": position,
        "edge": edge,
        "step": command_name,
        "class": recovery_class(command_name),
        "expected_partial": expected_partial.digest(),
        "change": difference(old, actual),
        "observed": observed,
        "reapplied": reapplied,
        "version": actual.version,
        "state": actual.digest(),
        "expected": expected.digest(),
        "action": action,
        "complete": actual == expected,
        "result": "再開・再適用とも一致",
    }


def competing_writer(url, target):
    db = sa.create_engine(url, isolation_level="AUTOCOMMIT")
    try:
        migrate(db, "upgrade", target, STAMP + 30)
        return read(db).digest()
    finally:
        db.dispose()


def parallel(backup, target, expected, pool):
    peer = []

    def launch(conn, cursor, statement, parameters, context, many):
        if classify(statement) == "版記録":
            peer.append(
                pool.submit(
                    competing_writer, db.url.render_as_string(hide_password=False), target
                ).result(timeout=45)
            )

    with backup.restore() as db:
        with hooks(db, before_cursor_execute=launch):
            try:
                migrate(db, "upgrade", target)
                outcome = "同じ結果"
            except CommandError as exc:
                if "expected to match" not in str(exc).lower():
                    raise
                outcome = "版記録の更新件数が0のため中止"
            except sa.exc.IntegrityError as exc:
                if target != "001" or VERSION not in str(exc):
                    raise
                outcome = "版記録の重複を拒否"
        if peer != [expected.digest()]:
            raise ValueError(f"{target}: 同時実行の結果が単独実行と異なります")
        check_final(db, "upgrade", target, expected)
    return {"outcome": outcome, "observed": peer[0]}


def verify_conversion(old, new, revision):
    """新規表は空、新規列は定めた初期値だけとし、既存の行は順序に依存せず全列を比較する。"""
    if new.version != [revision] or not old.rows.keys() <= new.rows.keys():
        raise ValueError(f"{revision}: 版・表の欠落")
    additions = []
    for name, rows in new.rows.items():
        if name == VERSION:
            continue
        if name not in old.rows:
            if rows:
                raise ValueError(f"{revision} {name}: 新設表への二重投入")
            additions.append(f"{name} 空表")
            continue
        previous = old.rows[name]
        if len(rows) != len(previous) or len(previous) != 3:
            raise ValueError(f"{revision} {name}: 行数が変わりました")
        fields = set(previous[0])
        if not fields <= rows[0].keys():
            raise ValueError(f"{revision} {name}: 旧列を破棄")
        extra = rows[0].keys() - fields
        defaults = {}
        for col in sorted(extra):
            backfill = (revision, name, col) == ("005", "api_keys", "created")
            defaults[col] = STAMP if backfill else None
            additions.append(f"{name}.{col} " + ("未設定時のみ移行時刻" if backfill else "NULL"))
        if any({**prior, **defaults} not in rows for prior in previous):
            raise ValueError(f"{revision} {name}: 保存列・初期値・補填値の不一致")
    return additions


def exercise(db, contract):
    blank = Backup(db)
    migrate(db, "bootstrap", "base")
    initial = read(db)
    if blank.state.rows or initial.rows != {VERSION: []}:
        raise ValueError("空のDBから版管理表を初期化できません")
    setup = [
        replay(blank, "bootstrap", "base", [("CREATE TABLE alembic_version", initial)], 0, edge)
        for edge in ("before", "after")
    ]
    scripts = ScriptDirectory.from_config(Config(CONFIG))
    steps = list(reversed(list(scripts.walk_revisions())))
    reports = {}
    with ProcessPoolExecutor(max_workers=1, mp_context=get_context("spawn")) as pool:
        for step in steps:
            revision = step.revision
            prior = step.down_revision or "base"
            old = Backup(db)
            up = reference(db, "upgrade", revision)
            new = Backup(db)
            contract(db, int(revision))
            additions = verify_conversion(old.state, new.state, revision)
            trials = []
            with new.restore() as control:
                down = reference(control, "downgrade", prior)
                verify_state(read(control), old.state, f"{revision} 取消")
            for backup, direction, target, points in (
                (old, "upgrade", revision, up),
                (new, "downgrade", prior, down),
            ):
                for i in range(len(points)):
                    for edge in ("before", "after"):
                        result = replay(backup, direction, target, points, i, edge)
                        trials.append({"direction": direction, **result})
            outcome = parallel(old, revision, new.state, pool)
            seed(db, old.state, new.metadata)
            loaded = Backup(db)
            with loaded.restore() as restored:
                recovered = read(restored)
                verify_state(recovered, loaded.state, f"{revision} 使用後の退避復元")
            reports[revision] = {
                "preserved": {n: sorted(rows[0]) for n, rows in old.state.rows.items() if n != VERSION},
                "introduced": additions,
                "trials": trials,
                "parallel": outcome,
                "before": old.state.digest(),
                "after": new.state.digest(),
                "populated": loaded.state.digest(),
                "restored": recovered.digest(),
                "prior": prior,
                "plan": {
                    direction: [name for name, _ in points]
                    for direction, points in (("upgrade", up), ("downgrade", down))
                },
            }
            print(f"{revision} {len(trials)}箇所の中断を確認", flush=True)
    return setup, reports
