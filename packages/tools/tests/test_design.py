"""全APIの入出力を出力し、再生成時に不要な文書を取り除く。"""

import json
import re
from pathlib import Path

from tsugite_db.design_names import design_tables

from packages.tools.ci.check_text import violations
from packages.tools.design.effects import SourceIndex, raw_sql
from packages.tools.design.generate import SIGNATURE, catalog, database_design, generate


def test_all_routes_inputs_outputs_and_cleanup(tmp_path):
    """全APIの入出力を出力し、再生成時に不要な文書を取り除く"""
    generate(tmp_path)
    files = {p.relative_to(tmp_path): p.read_bytes() for p in tmp_path.rglob("*.md")}
    _, routes = catalog(True)
    landing = (tmp_path / "README.md").read_text()
    pages = tmp_path / "apis"
    index = (pages / "README.md").read_text()
    assert "](apis/README.md)" in landing and "operationId" not in landing
    for target in (
        "db/database.md",
        "db/schemas.md",
        "db/crud.md",
        "infra/README.md",
        "dev-rules/definition-of-done.md",
    ):
        assert f"]({target})" in landing
    for path, method in routes:
        assert f"[{method} `{path}`]" in index
    links = re.findall(r"\[[A-Z]+ `[^`]+`\]\(([^)]+)\)", index)
    assert len(links) == len(routes)
    assert all((pages / target).is_file() for target in links)
    (pages / "removed.md").write_text(SIGNATURE + "\n")
    (pages / "manual.md").write_text("# 個別メモ\n")
    generate(tmp_path)
    assert not (pages / "removed.md").exists() and (pages / "manual.md").exists()
    assert all((tmp_path / p).read_bytes() == content for p, content in files.items())
    issue = (pages / "post-api-keys.md").read_text()
    assert all(t in issue for t in ["Authorization: Bearer", "KeyInput", "IssuedKey", "201", "422"])
    invoke = (pages / "post-api-invoke-key-environment-project-tail.md").read_text()
    assert all(t in invoke for t in ["X-API-Key", "invocation_logs", "secretsmanager", "lambda", "502"])
    exchange = (pages / "post-api-auth-token.md").read_text()
    assert all(
        t in exchange
        for t in ["client_secret", "Authorization: Bearer", "expires_in", "credential_leases"]
    )
    credential = (pages / "post-api-credentials.md").read_text()
    assert (
        "| api_keys | C | レコードを追加 | db.add |" in credential
        and "| api_keys | U |" not in credential
    )
    rotate = (pages / "post-api-credentials-key_id-rotate.md").read_text()
    assert "| api_keys | U | 秘密値を照合するためのハッシュ値を設定 | digest に代入" in rotate
    ndjson = (pages / "get-api-access-logs-download.md").read_text()
    assert all(t in ndjson for t in ["application/x-ndjson", "X-Next-Cursor", "Content-Disposition"])


def test_cedar_permissions_match_openapi_and_routes(tmp_path):
    """各ルートと画面を一度だけ掲載し、各アクションのCedar条件がOpenAPIの定義と一致する。"""
    from app.authorization.boundary import SESSION_ROUTES
    from app.authorization.contract import EXTENSION
    from cedarpy import policies_to_json_str

    from packages.tools.design import cedar
    from packages.tools.design import screens as screen_specs

    spec, routes = catalog(True)
    contract = spec[EXTENSION]
    generate(tmp_path)
    page = (tmp_path / "apis/authorization.md").read_text()
    specs = screen_specs.render()
    roles = screen_specs.screen_roles()
    portal, rest = page.split("## 商品API呼び出し")
    invocation, session = rest.split("## 専用の認証処理などを使う操作")

    def targets(section):
        return re.findall(r"^\| `([^`]+)` \|", section, re.MULTILINE)

    for text, group, operations, screens in (
        (portal, "portal", contract["apiActions"], contract["screenActions"]),
        (invocation, "invocation", contract["invocationActions"], {}),
    ):
        parts = re.split(r"^### `([^`]+)`$", text, flags=re.MULTILINE)
        sections = dict(zip(parts[1::2], parts[2::2], strict=True))
        definitions = contract["policies"][group]
        assert sections.keys() == definitions.keys()
        for action, section in sections.items():
            (block,) = re.findall(r"^```cedar\n(.*?)\n```$", section, re.MULTILINE | re.DOTALL)
            rules = json.loads(policies_to_json_str(block))["staticPolicies"]
            assert list(rules.values()) == [definitions[action]]
            assert sorted(targets(section)) == sorted(
                key for key, value in operations.items() if value == action
            )
            description = contract["descriptions"][group][action]
            assert description in section.split("#### 許可条件（Cedar）")[0].splitlines()
            deployed = (cedar.OUT / f"{group}.cedar").read_text(encoding="utf-8")
            assert f"// {action}: {description}\n{block}\n" in deployed
            screen_table, api_table = section.split("#### 画面一覧")[1].split("#### API一覧")
            rows = re.findall(
                r"^\| \[`#/(.+?)`\]\(\.\./screens\.md#([^)]+)\) \| (.+) \|$", screen_table, re.MULTILINE
            )
            paths = sorted(key for key, value in screens.items() if value == action)
            assert len(rows) == len(paths)
            for (display, anchor, role), path in zip(rows, paths, strict=True):
                assert display == path + ("…" if path.endswith("/") else "")
                assert role == roles[path] and role.strip()
                assert specs.count(f'<a name="{anchor}"></a>') == 1
                heading = specs.split(f'<a name="{anchor}"></a>')[1].strip().splitlines()[0]
                assert heading.endswith(f"`#/{display}`")
            if not paths:
                assert "対象画面なし。" in screen_table
            if action not in operations.values():
                assert "対象APIなし。" in api_table
    assert sorted(targets(session)) == sorted(SESSION_ROUTES)
    expected = {f"{method} {route.path}" for (_, method), (route, _) in routes.items()}
    assert sorted(targets(page)) == sorted(expected)
    for link in re.findall(r"\]\(([^)]+\.md)\)", page):
        assert (tmp_path / "apis" / link).is_file()


def test_screen_api_usage_in_both_directions(tmp_path):
    """全画面と全APIを掲載し、画面固有の取得・送信・未特定の通信を両方向から確認できる。"""
    from app.authorization.contract import EXTENSION

    spec, routes = catalog(True)
    generate(tmp_path)
    page = (tmp_path / "apis/screen-usage.md").read_text()
    forward, reverse = page.split("## 画面別")[1].split("## API別")
    reverse, dynamic = reverse.split("## 動的な送信先")

    def rows(section):
        return [line.strip("| ").split(" | ") for line in section.splitlines() if line.startswith("| ")][
            2:
        ]

    def api(cell):
        match = re.search(r"\[([A-Z]+) `([^`]+)`\]\(([^)]+)\)", cell)
        assert match and (tmp_path / "apis" / match[3]).is_file()
        return match[2], match[1]

    screens = {
        name: {api(link) for link in calls.split("<br>") if link != "検出なし"}
        for name, calls in rows(forward)
    }
    assert {key for name in screens for key in re.findall(r"`([^`]+)`", name)} == set(
        spec[EXTENSION]["screenActions"]
    )
    callers = {api(link): set(names.split("<br>")) - {"検出なし"} for link, names in rows(reverse)}
    assert set(callers) == set(routes)
    for operation, names in callers.items():
        assert names == {name for name, calls in screens.items() if operation in calls}
    assert {("/api/chat", "GET"), ("/api/chat", "POST")} <= screens["チャット（`chat`）"]
    assert screens["ホーム（`home`）"] == set()
    assert screens["利用状況（`dashboard`）"] == {
        ("/api/dashboard", "GET"),
        ("/api/dashboard/active-entitlements", "GET"),
        ("/api/metrics", "GET"),
        ("/api/access-logs", "GET"),
        ("/api/requests", "GET"),
        ("/api/workspace", "GET"),
    }
    assert screens["使い方ガイド（`guide`）"] == set()
    assert screens["自分のプロフィール（`profile`）"] == {
        ("/api/me/profile", "GET"),
        ("/api/me/profile", "PATCH"),
        ("/api/workspace", "GET"),
    }
    assert "自分の申請（`mine`）" not in callers["/api/publication-requests", "GET"]
    assert callers["/api/workspace/unit-summaries", "GET"] == {
        "部署（`departments`）",
        "部署詳細（`departments/`）",
        "プロジェクト（`projects`）",
        "プロジェクト詳細（`projects/`）",
        "部署一覧（`workspace`）",
    }
    assert callers["/api/workspace/units/{key}/lifecycle-preview", "GET"] == {
        "部署詳細（`departments/`）",
        "プロジェクト詳細（`projects/`）",
    }
    assert not callers["/api/health", "GET"]
    assert "ログイン後の共通操作" in callers["/api/notifications/count", "GET"]
    assert "ログイン後の共通操作" in callers["/api/catalog-page", "GET"]
    assert "ポータル起動" in callers["/api/config", "GET"]
    assert "APIクライアント（`console`）" in dynamic and "manual_request.send" in dynamic


def test_database_definitions_link_each_table_model():
    """各テーブルの定義から同じ物理名のQuint仕様を開ける。"""
    document = "\n".join(database_design())
    directory = Path(__file__).resolve().parents[3] / "docs/generated/db"
    for table, _ in design_tables():
        section = document.split(f'<a id="{table.name}"></a>', 1)[1].split('<a id="', 1)[0]
        target = f"../../../tests/formal/tables/{table.name}.qnt"
        assert f"[テーブルの形式仕様]({target})" in section
        assert (directory / target).resolve().is_file()


def test_crud_matrices_cover_all_routes_and_match_per_api_evidence(tmp_path):
    """CRUD表の全APIを個別設計書の根拠と照合できる"""
    from tsugite_db.design_names import table_names

    generate(tmp_path)
    document = (tmp_path / "db/crud.md").read_text()
    sql, aws = document.split("## AWSサービス別の操作表")
    _, routes = catalog(True)
    for section, heading in ((sql, "SQLテーブル"), (aws, "AWSサービス")):
        section = section.split("\n## 静的解析で特定できなかった操作")[0]
        rows = [row.strip("|").split(" | ") for row in section.splitlines() if row.startswith("| ")]
        resources = [re.search(r"`([^`]+)`", cell)[1] for cell in rows[0][1:]]
        used = set()
        seen = set()
        for api, *cells in rows[2:]:
            match = re.search(r"\[(\w+) `([^`]+)`\]\((\.\./apis/[^)]+)\)", api)
            method, path, file = match.groups()
            assert (path, method) not in seen
            seen.add((path, method))
            detail = (
                (tmp_path / "db" / file).read_text().split(f"### {heading}\n\n")[1].split("\n\n", 1)[0]
            )
            expected = {}
            for row in detail.splitlines()[2:]:
                _, physical, actions, *_ = row.strip(" |").split(" | ")
                expected.setdefault(physical, set()).update(actions.split("/"))
            assert len(cells) == len(resources)
            used.update(expected)
            assert set(expected) <= set(resources)
            for resource, cell in zip(resources, cells, strict=True):
                actions = expected.get(resource, set())
                ordered = [v for v in ("C", "R", "U", "D", "実行", "要確認") if v in actions]
                assert cell.strip() == ("/".join(ordered) or "—"), (path, method, resource)
        assert resources == sorted(table_names() if heading == "SQLテーブル" else used)
        assert seen == set(routes)


def test_sqlalchemy_and_conditional_aws_writes():
    """ORMの操作と条件付きAWS書き込みを設計解析で追跡できる"""
    index = SourceIndex()

    def effects(key):
        return {(kind, name, action) for kind, name, action, *_ in index.trace([key]).effects}

    deleted = effects("app.apis.provider.register.delete")
    assert ("SQL", "assets", "U") in deleted and ("SQL", "assets", "D") not in deleted
    assert ("SQL", "audit_events", "C") in deleted
    assert not any(
        table == "assets" and detail in {"status に代入", "decision_note に代入"}
        for _, table, _, _, _, detail in index.trace(["app.apis.provider.register.delete"]).effects
    )
    assert effects("app.integrations.spec_archive.archive_spec") == {("AWS", "s3", "C")}
    assert ("AWS", "cognito-idp", "実行") in effects(
        "app.apis.organization.browser_session.open_browser_session"
    )
    invite = effects("app.apis.organization.members.invite")
    assert {("AWS", "cognito-idp", "C"), ("AWS", "cognito-idp", "D")} <= invite


def test_sql_sources_relative_import_recursion_and_dynamic_sql(tmp_path):
    """相対インポートと再帰をたどり、動的SQLを識別できる"""
    module = tmp_path / "example"
    module.mkdir()
    (module / "routes.py").write_text(
        "from .store import read as lookup\ndef route(db):\n    lookup(db)\n"
    )
    (module / "store.py").write_text(
        'from sqlalchemy import text\ndef read(db):\n    db.execute(text("SELECT * FROM inventory"))\n'
        '    db.execute(text(db.info["sql"]))\n    read(db)\n'
    )
    facts = SourceIndex([tmp_path]).trace(["example.routes.route"])
    assert {x[1] for x in facts.effects} == {"inventory"}
    assert {x[0] for x in facts.unresolved} == {"example.store.read"}
    assert set(
        raw_sql("WITH src AS (SELECT id FROM items) INSERT INTO history (id) SELECT id FROM src")
    ) == {("items", "R"), ("history", "C")}
    assert list(raw_sql("DELETE FROM items WHERE id=1")) == [("items", "D")]


def test_text_policy():
    """UTF-8の正常な文書を許可し、異常な符号化や改行を検出する"""
    assert not list(violations("設計\n".encode()))
    for invalid in [b"abc", b"abc\n\n", b"abc\r\n", b"\xff\n", b"\xef\xbb\xbftext\n"]:
        assert list(violations(invalid))


def test_openapi_preserves_wire_names_and_labels_them_in_context(monkeypatch):
    """OpenAPIの通信上の項目名を保ち、用途に応じた和名を表示する"""
    from app.main import create_app
    from fastapi.testclient import TestClient
    from openapi_spec_validator import validate

    monkeypatch.setenv("TSUGITE_DEMO", "1")
    monkeypatch.delenv("AWS_LAMBDA_FUNCTION_NAME", raising=False)
    client = TestClient(create_app())
    schema = client.get("/api/openapi.json").json()
    validate(schema)
    assert client.get("/api/health").json() == {"status": "ok"}
    operation = schema["paths"]["/api/apis/{key}"]["get"]
    assert operation["operationId"] == "detail"
    assert operation["parameters"][0]["x-ja-name"] == "カタログ掲載APIの識別子"
    records = schema["components"]["schemas"]
    for model, expected in (
        ("Health", "サービスの稼働状態"),
        ("Right", "利用申請の審査状態"),
        ("AccessLog", "HTTPステータスコード"),
    ):
        assert records[model]["properties"]["status"]["title"] == expected
    assert records["ReleaseEntry"]["properties"]["removed"]["title"] == "削除した操作・構成要素"
    assert records["Removed"]["properties"]["removed"]["title"] == "所属を解除したか"


def test_nested_contracts_preserve_legacy_records_and_follow_field_annotations():
    """過去に保存した独自項目を返しつつ、公開する入れ子の型をフィールド宣言から取得する。"""
    from app.schemas.catalog.access import Right

    evidence = {"legacy_key": {"retired_option": True}, "steps": ["previous-format"]}
    grant = Right(
        id="grant",
        asset_id="asset",
        project="consumer",
        environment="sandbox",
        reason="利用申請",
        status="approved",
        revision=1,
        application=evidence,
    )
    assert grant.model_dump()["application"] == evidence
    spec, _ = catalog(True)
    schemas = spec["components"]["schemas"]
    assert schemas["Right"]["properties"]["application"]["$ref"].endswith("/ApplicationEvidence")
    assert schemas["Detail"]["properties"]["offers"]["additionalProperties"]["$ref"].endswith(
        "/PublishedOffer"
    )
    assert schemas["Detail"]["properties"]["releases"]["items"]["$ref"].endswith("/ReleaseEntry")


def test_unit_transfer_and_delete_crud():
    """移管する5表の取得・追加・削除と、単純削除の範囲別ルール・互換マーカーの後処理を照合する。"""
    index = SourceIndex()
    prefix = "app.apis.organization.unit_lifecycle."
    transfer = index.trace([prefix + "transfer_unit"])
    delete = index.trace([prefix + "delete_unit"])
    preview = index.trace([prefix + "lifecycle_preview"])
    scoped = "scoped_operation_rules"
    legacy = {"access_rights", "affiliations", "alert_rules", "credential_rules"}
    tables = legacy | {scoped}
    moving = tables - {"affiliations"}
    guard = "app.core.scoped_operation_compat.update_legacy_guard"
    assert not transfer.unresolved and not delete.unresolved and not preview.unresolved
    assert {
        (table, action)
        for _, table, action, func, *_ in transfer.effects
        if func == prefix + "move_record"
    } == {(table, action) for table in moving for action in "CD"}
    assert {
        (table, action)
        for _, table, action, func, *_ in transfer.effects
        if func == prefix + "existing_destination"
    } == {(table, "R") for table in moving}
    assert {
        (table, action)
        for _, table, action, func, *_ in preview.effects
        if func == prefix + "existing_destination" and table != scoped
    } == {(table, "R") for table in legacy - {"affiliations"}}
    # 範囲別ルールの移管先照会は generator 式の行型を解析器が追えていない。
    # 元の行型の読取と全経路の読取専用を固定し、実際の重複阻止はHTTP試験でも照合する。
    assert ("SQL", scoped, "R", prefix + "lifecycle_preview") in {e[:4] for e in preview.effects}
    assert {action for kind, _table, action, *_ in preview.effects if kind == "SQL"} == {"R"}
    assert {
        action
        for _, table, action, func, *_ in transfer.effects
        if table == "affiliations" and func == prefix + "migrate_references"
    } >= set("RCD")
    assert prefix + "move_record" not in delete.calls
    # 旧4表は移管用の書込みをせず、単純廃止で元の範囲別ルールだけを削除する。
    assert {
        (table, action)
        for _, table, action, func, *_ in delete.effects
        if table in tables and func != guard
    } == {(table, "R") for table in tables} | {(scoped, "D")}
    assert {
        (table, action)
        for kind, table, action, func, *_ in delete.effects
        if kind == "SQL" and func == guard
    } == {(scoped, "R")} | {("credential_rules", action) for action in "CRUD"}
    assert ("SQL", scoped, "D", prefix + "migrate_references") in {e[:4] for e in delete.effects}
    assert ("SQL", "audit_events", "C") in {e[:3] for e in delete.effects}


def test_unknown_row_and_reassigned_guard_remain_conservative(tmp_path):
    """型が不明な行は要確認に残し、再代入された引数による条件では書き込み候補を残す。"""
    (tmp_path / "sample.py").write_text(
        "def route(db, row):\n    write(db, row, enabled=False)\n"
        "def write(db, row, enabled):\n    enabled = row.active\n"
        "    if enabled:\n        db.add(type(row)())\n"
    )
    facts = SourceIndex([tmp_path]).trace(["sample.route"])
    assert {note for _, _, note in facts.unresolved} == {"ORM書込先"}
    assert not facts.effects


def test_route_proofs_distinguish_fallbacks_from_explicit_contracts(monkeypatch):
    """通常の公開操作、転送、別名、稼働確認を各々の根拠へ分け、SQL更新先の未解決を拒否する。"""
    from types import SimpleNamespace

    import pytest

    from packages.tools.design import refinement_evidence as proof

    linked = proof.requirement_operations()
    explicit, evidence = next(iter(linked.items()))
    operations = (
        explicit,
        "portal/GET /api/invoke/{path}",
        "sample/HEAD /",
        "sample-root/example",
        "sample/health_health_get",
        "portal/unclassified",
    )
    monkeypatch.setattr(proof, "snapshot", lambda: operations)
    routes = {item.operation: item for item in proof.route_obligations()}
    assert routes[explicit].evidence == evidence
    assert "上流呼出回数" in routes[operations[1]].assertion
    assert "接続確認" in routes[operations[2]].assertion
    assert [routes[op].kind for op in operations[3:]] == [
        "根拠付き対象外",
        "根拠付き対象外",
        "実装適合性",
    ]
    public = SimpleNamespace(dependant=object(), include_in_schema=True)
    record = (public, {"operationId": "fixture"})
    monkeypatch.setattr(
        proof, "catalog", lambda demo: ({}, {("/fixture", "PUT"): record} if not demo else {})
    )
    monkeypatch.setattr(proof, "dependencies", lambda dependant: ())
    facts = SimpleNamespace(unresolved=[], effects=[("SQL", "records", "R"), ("SQL", "records", "U")])
    monkeypatch.setattr(proof, "SourceIndex", lambda: SimpleNamespace(trace=lambda functions: facts))
    writes = proof.write_obligations()
    assert (
        len(writes) == 1 and writes[0].operation == "PUT /fixture" and writes[0].tables == ("records",)
    )
    facts.effects = [("SQL", "records", "R")]
    assert not proof.write_obligations()
    facts.unresolved = ["unknown"]
    with pytest.raises(AssertionError, match="PUT /fixture: 更新先を特定できません"):
        proof.write_obligations()


def test_security_and_schema_docs_preserve_alternatives():
    """複数の認証方式と許可しない追加項目を、公開仕様どおりに記載する。"""
    from packages.tools.design.generate import fields, schema_label, security

    spec = {
        "components": {
            "securitySchemes": {
                "token": {"type": "http", "scheme": "bearer"},
                "key": {"type": "apiKey", "in": "header", "name": "X-Key"},
                "oauth": {"type": "oauth2"},
            }
        }
    }
    result = security(spec, {"security": [{"token": [], "key": []}, {"oauth": ["read"]}, {}]})
    assert (
        result
        == "認証ヘッダー（Authorization: Bearer <資格情報>） ＋ header の X-Key または oauth2 read または 認証不要"
    )
    assert schema_label({}, False) == "入力不可" and schema_label({}, True) == "任意の型"
    assert "定義外の項目は禁止" in schema_label({}, {"type": "object", "additionalProperties": False})
    assert not list(fields({}, False))
