"""API・非HTTPの実行証跡と行集合の照合が、経路の取り違えや過剰な読み書きを拒否することを確認する。"""

import inspect
import json
from collections import Counter
from copy import deepcopy
from hashlib import sha256
from pathlib import Path

from fastapi.testclient import TestClient
from sample_api.core.database import SampleDatabase
from sample_api.main import PRODUCTS, app

from tests.support.operation_contract import command, observe, review
from tests.support.operation_rows import ADMIN, roster, target, verify_admin
from tests.support.operation_sql import template


def sample_expectation(endpoint, operation, fields):
    """SQLやバインド値を参照せず、商品ごとの見本データ、公開パラメーターと返却型から計算する。"""
    db = inspect.getmodule(endpoint).db
    columns = tuple(row["name"] for row in db.connection.execute("PRAGMA table_info(records)"))
    key, dimension, *_, measure = columns
    records = [dict(zip(columns, row, strict=True)) for row in sorted(db.rows)]
    name = endpoint.__name__
    keys = {p["name"]: p["example"] for p in operation.get("parameters", []) if p["in"] == "path"}
    conditions = {
        p["name"]: p["schema"]["default"] for p in operation.get("parameters", []) if p["in"] == "query"
    }
    if name == "detail":
        records = [r for r in records if r[key] == keys[key]]
    elif name == "next_day":
        records = [r for r in records if r[key] >= conditions["on_or_after"]][:1]
    elif name == "preview_order":
        records = [{**records[0], "units": 7}]
    elif name.startswith("by_"):
        counts = Counter(r[dimension] for r in records)
        records = [{dimension: k, "count": n} for k, n in sorted(counts.items())]
    elif name == "below_limit":
        records = sorted(
            (r for r in records if r[measure] <= conditions["maximum"]),
            key=lambda r: (r[measure], r[key]),
        )
    elif name.endswith("_summary"):
        values = [r[measure] for r in records]
        if fields == ("total",):
            return [{"total": sum(values)}]
        if fields not in (("minimum", "maximum"), ("minimum_" + measure, "maximum_" + measure)):
            raise ValueError(f"未定義の集計列 {fields}")
        return [{fields[0]: min(values), fields[1]: max(values)}]
    elif not name.startswith("list_"):
        raise ValueError(f"未定義の商品操作 {name}")
    return [{field: row[field] for field in fields} for row in records]


def test_queries_keep_sample_result_sets(monkeypatch, record_property):
    """全商品と既定パスで、応答の全行・全列・重複数を読み取り専用SQLiteの検索結果と照合する。"""
    results = {}
    observed = []

    def measured(method):
        def capture(database, model, query, *params):
            conn = database.connection
            assert conn.execute("PRAGMA query_only").fetchone()[0] == 1, "[sample-read-only]"
            sql = template(query)
            assert command(sql) is None and " FROM records" in sql
            before = conn.total_changes
            result = method(database, model, query, *params)
            assert before == conn.total_changes
            rows = [dict(row) for row in conn.execute(query, params)]
            observed.append((sql, rows, method.__name__ == "one", tuple(model.model_fields)))
            return result

        return capture

    for name in ("one", "all"):
        monkeypatch.setattr(SampleDatabase, name, measured(getattr(SampleDatabase, name)))
    with TestClient(app) as client:
        assert client.head("/").status_code == 204 and not observed
        results["sample/HEAD /"] = {"route": "HEAD /", "status": 204, "sql": [], "count": 0}
        for slug, product in [*PRODUCTS.items(), ("sample-root", PRODUCTS["warehouse-stock"])]:
            prefix = "" if slug == "sample-root" else "/" + slug
            for path, methods in product.openapi()["paths"].items():
                for method, op in methods.items():
                    operation = slug + "/" + op["operationId"]
                    params = {
                        p["name"]: p["example"] for p in op.get("parameters", []) if p["in"] == "path"
                    }
                    url = prefix + path.format(**params)
                    observed.clear()
                    extra = {"json": {"units": 7}} if method == "post" else {}
                    response = client.request(method, url, **extra).raise_for_status()
                    assert response.status_code == 200 and operation not in results
                    route = next(
                        r
                        for r in product.routes
                        if getattr(r, "path", "") == path and method.upper() in r.methods
                    )
                    source = str(Path(inspect.getfile(route.endpoint)).relative_to(Path.cwd()))
                    detail = {
                        "route": f"{method.upper()} {prefix}{path}",
                        "file": source,
                        "status": 200,
                        "sql": [],
                        "count": 0,
                    }
                    body = response.json()
                    if path == "/health":
                        assert not observed and body == {"status": "ok"}
                    else:
                        ((sql, rows, one, fields),) = observed
                        expected = sample_expectation(route.endpoint, op, fields)
                        assert rows == expected, "[sample-query-spec]"
                        if isinstance(body, dict) and list(body) == ["items"]:
                            body = body["items"]
                        assert ([body] if one else body) == expected, "[sample-row-multiset]"
                        detail.update(
                            sql=[sql], count=len(rows), columns=sorted(rows[0]) if rows else []
                        )
                    results[operation] = detail
    record_property("sample_operations", json.dumps(results, ensure_ascii=False))


def failure(function, *args):
    try:
        function(*args)
    except ValueError as exc:
        return str(exc)
    return ""


def observed_operation():
    sql = "UPDATE access_rights SET status=? WHERE id=?"
    key = sha256(sql.encode()).hexdigest()[:20]
    record = {
        "test": "test_apply",
        "route": "POST /grant",
        "status": 200,
        "read": {"access_rights": ["id"]},
        "changes": [{"table": "access_rights", "verb": "U", "row": 1, "columns": ["status"]}],
        "sql": [{"id": key, "outcome": "commit", "origin": "app.py:1"}],
        "competing": [],
    }
    return {"commit": "a", "passed": True, "queries": {key: sql}, "records": [record]}


def test_operation_requires_own_commit():
    """同じ表を別経路で更新した結果やロールバック・自己代入・未実行の結果を必要な確定行に数えない。"""
    op = {
        "route": "POST /grant",
        "sql": ["R access_rights get", "U access_rights approve"],
        "symbols": {},
    }
    operations = {"grant": op}
    cases = {"test_apply"}
    data = observed_operation()
    assert review(operations, cases, data, "a")["grant"]["observations"]["U access_rights"] == [0]
    for key, bad in (("commit", "b"), ("passed", False)):
        assert "SHA" in failure(review, operations, cases, {**data, key: bad}, "a")
    record = data["records"][0]
    record["sql"][0]["outcome"] = "rollback"
    assert "確定SQL" in failure(review, operations, cases, data, "a"), "[crud-rollback]"
    record["sql"][0]["outcome"] = "commit"
    record["changes"] = []
    assert "未観測" in failure(review, operations, cases, data, "a"), "[crud-no-change]"
    data = observed_operation()
    data["records"][0]["route"] = "POST /other"
    assert "未観測" in failure(review, operations, cases, data, "a"), "[crud-route]"
    data = observed_operation()
    data["records"].append({**data["records"][0], "route": "worker.send"})
    assert "未登録" in failure(review, operations, cases, data, "a"), "[crud-unknown]"


def test_operation_rejects_forbidden_access():
    """許可外の表の読取り、拒否時の業務更新、未解決のSQL、未確定の取引を別々に検出する。"""
    data = observed_operation()
    r = data["records"][0]
    queries = data["queries"]
    commands = {k: command(v) for k, v in queries.items()}
    args = (queries, commands, {"R access_rights", "U access_rights"})
    assert observe(r, *args)[0] == args[2]
    for status in (0, 403, 409, 500):
        assert "業務更新" in failure(observe, {**r, "status": status}, *args), "[crud-rejected]"
    assert "許可外" in failure(observe, {**r, "read": {"api_keys": ["digest"]}}, *args), "[crud-read]"
    assert "発行SQL" in failure(observe, r, queries, commands, {"R access_rights"})
    r["sql"][0]["outcome"] = "open"
    assert "不明" in failure(observe, r, *args)
    assert "未解決" in failure(command, "CALL hidden()")
    assert (
        template("SELECT id FROM records WHERE item='private' AND score=99 /*secret*/")
        == "SELECT id FROM records WHERE item=? AND score=? ?"
    )


def test_administrator_storage_guards():
    """外部から引継いだ名簿で最後の一人・削除済み本人・所属・版・監査の整合性を照合する。"""
    before = {
        "directory_tree": {},
        "portal_members": {("retired",): {"deleted": True}},
        "affiliations": {},
    }
    external = {"first", "retired"}
    assert roster(before, external) == {"first"}
    after = deepcopy(before)
    after["directory_tree"][("admin_roles",)] = {"revision": 1, "units": '["first", "second"]'}
    audits = [{"action": "admin.grant", "target_subject": "second"}]
    args = (ADMIN, before, after, "second", True, audits, external)
    assert verify_admin(*args) is None
    audits.append(audits[0])
    assert "監査件数" in failure(verify_admin, *args), "[roster-audit]"
    audits.pop()
    after["affiliations"][("second", "team")] = {"active": False}
    assert "所属" in failure(verify_admin, *args), "[roster-affiliation]"
    after["affiliations"].clear()
    after["directory_tree"][("admin_roles",)]["units"] = "[]"
    assert "有効管理者" in failure(verify_admin, ADMIN, before, after, "first", False, [], external), (
        "[roster-last]"
    )
    after["directory_tree"][("admin_roles",)]["units"] = '["first","first"]'
    assert "重複" in failure(roster, after, external)


def test_target_confines_identity_and_environment():
    """他の本人、環境、版に存在する同じ組織の行を操作対象に含めない。"""
    url = "POST /api/requests/{key}/{project}/{environment}"
    request = {"key": "item", "project": "p", "environment": "sandbox"}
    row = {"asset_id": "item", "project": "p", "environment": "sandbox", "id": "item/p/sandbox"}
    assert target(url, "access_rights", row, "U", request, {}, {}, [])
    assert not target(
        url, "access_rights", {**row, "environment": "production"}, "U", request, {}, {}, []
    ), "[crud-environment]"
    for field, value in (("id", "item/p/production"), ("asset_id", "other-version")):
        assert not target(url, "access_rights", {**row, field: value}, "U", request, {}, {}, []), (
            "[crud-version]"
        )
    url = "PATCH /api/members/{subject}/profile"
    assert not target(
        url, "portal_member_profiles", {"subject": "other"}, "U", {"subject": "self"}, {}, {}, []
    ), "[crud-member]"
    assert target(
        url, "portal_member_profiles", {"subject": "self"}, "U", {"subject": "self"}, {}, {}, []
    )


def test_read_result_projection():
    """契約外の列、一覧の重複、履歴の内部情報と読取観測の欠落を別々に拒否する。"""
    from httpx import Response

    from tests.support.operation_results import projection

    schema = {"type": "array", "items": {"properties": {"id": {}, "name": {}}}}
    operation = {"responses": {"200": {"content": {"application/json": {"schema": schema}}}}}
    document = {"paths": {"/visible": {"get": operation}}}
    route = "GET /visible"
    entries = [{"id": "first", "name": "private-value"}, {"id": "second", "name": "private-value"}]
    summary = projection(document, route, Response(200, json=entries))
    assert summary == dict(format="application/json", rows=2, identities=2, columns=["id", "name"])
    for invalid, why in (
        ([entries[0]] * 2, "重複"),
        ([dict(entries[0], secret="private-value")], "公開仕様"),
    ):
        error = failure(projection, document, route, Response(200, json=invalid))
        assert why in error and "private-value" not in error, "[read-projection]"
    invalid = Response(
        200,
        headers={"content-type": "application/x-ndjson"},
        content=b'{"request_id":"private-value","limit_kind":"hidden"}\n',
    )
    assert "内部" in failure(projection, document, route, invalid), "[read-export]"
    assert projection(document, route, Response(422, content=b"{")) is None
    sql = "SELECT access_rights.id FROM access_rights"
    key = sha256(sql.encode()).hexdigest()[:20]
    op = {"visible": {"route": route, "sql": ["R access_rights access"], "symbols": {}}}
    event = {
        "test": "test_visible",
        "route": route,
        "status": 200,
        "read": {"access_rights": ["id"]},
        "changes": [],
        "sql": [{"id": key, "outcome": "rollback", "origin": "app.py:1"}],
        "competing": [],
        "responses": [summary],
    }
    data = {"commit": "a", "passed": True, "queries": {key: sql}, "records": [event]}
    assert review(op, {"test_visible"}, data, "a")["visible"]["read_only"]
    for responses in ([], [{**summary, "identities": 3}]):
        event["responses"] = responses
        assert "読取結果" in failure(review, op, {"test_visible"}, data, "a"), "[read-observation]"
