"""業務の受入テストで発行したSQLと、HTTP操作ごとに確定した行の差分を表別に照合する。"""

import argparse
import json
import re
import sqlite3
import tomllib
from collections import defaultdict
from pathlib import Path

import pytest
from sqlalchemy import event, select
from starlette.routing import compile_path
from tsugite_db.models import Base
from tsugite_db.session import engine

from packages.tools.design.requirement_model import REQUIREMENTS
from packages.tools.testing.requirement_evidence import AWS, catalog
from tests.support.quint import CASES
from tests.support.table_invariants import check_rows, check_transfer

ROOT = Path(__file__).resolve().parents[2]
BACKEND = "packages/backend/tests/"

# 受入条件を観測するHTTP操作と、そこで必要となる各表の操作。準備用の直接SQLは含めない。
CONTRACTS = {
    "test_operation_policy.py::test_scoped_operation_persisted_lifecycle": {
        "PUT /api/apis/{key}/operation-policy": {"scoped_operation_rules": "CRUD"},
        "GET /api/apis/{key}/operation-policy": {"scoped_operation_rules": "R"},
    },
    "test_stop_reasons.py::test_stop_reasons_follow_confirmed_transitions": {
        "PUT /api/apis/{key}/suspension": {"stop_reasons": "C"},
        "PUT /api/workspace/units/{key}/state": {"stop_reasons": "C"},
        "GET /api/audit/stop-reason": {"stop_reasons": "R"},
    },
    "test_quint_upstream_quota.py::test_shared_traffic_history": {
        "PUT /api/apis/{key}/traffic-limits/{environment}": {"upstream_limits": "CRUD"},
        "GET /api/apis/{key}/traffic-limits": {"upstream_limits": "R"},
    },
    "test_quint_interest.py::test_product_interest": {
        "GET /api/apis/{key}": {"catalog_activity": "C"},
        "GET /api/catalog-interest": {"catalog_activity": "R"},
    },
    "test_quint_governance.py::test_reserved_name_history": {
        "POST /api/apis": {"asset_routes": "CR", "assets": "C"},
        "PUT /api/apis/{key}": {"asset_routes": ""},
        "DELETE /api/apis/{key}": {"assets": "RU", "asset_routes": ""},
    },
    "test_governance.py::test_listing_revisions": {
        "DELETE /api/apis/{key}": {"assets": "U", "access_rights": "U", "audit_events": "C"},
    },
    "test_quint_grants.py::test_grant_history": {
        "POST /api/apis/{key}/requests": {"access_rights": "C"},
        "POST /api/requests/{key:path}": {"access_rights": "RU"},
    },
    "test_quint_governance.py::test_retirement_history": {
        "PUT /api/workspace/units/{key}": {"directory_tree": "CRU"},
        "POST /api/workspace/units/{key}/transfer": {"directory_tree": "U"},
    },
    "test_quint_governance.py::test_membership_history": {
        "PUT /api/workspace/memberships": {"affiliations": "CRU"},
        "DELETE /api/workspace/memberships": {"affiliations": "U"},
    },
    "test_required_products.py::test_project_transfer_with_established_usage": {
        "DELETE /api/workspace/units/{key}": {
            "access_rights": "",
            "alert_rules": "",
            "credential_rules": "",
            "affiliations": "",
        },
        "POST /api/workspace/units/{key}/transfer": {
            "access_rights": "CD",
            "alert_rules": "CD",
            "credential_rules": "CD",
            "affiliations": "CD",
        },
    },
    "test_product_offers.py::test_publication_history_and_archive_failures": {
        "POST /api/apis/{key}/publication-decisions": {"spec_releases": "C"},
        "GET /api/apis/{key}": {"spec_releases": "R"},
    },
    "test_quint_grants.py::test_ordered_history": {
        "POST /api/requests/{key:path}": {"access_rights": "U"},
    },
    "test_quint_governance.py::test_private_inquiry_history": {
        "POST /api/inquiries": {"inquiries": "C"},
        "PUT /api/inquiries/{key}/reply": {"inquiries": "U", "audit_events": "C"},
        "GET /api/inquiries": {"inquiries": "R"},
        "GET /api/inquiry-board": {"inquiries": "R"},
    },
    "test_provider_inquiries.py::test_provider_inquiry_sharing_assignment_and_revocation": {
        "POST /api/provider-inquiries": {"provider_inquiries": "C"},
        "GET /api/provider-inquiries": {"provider_inquiries": "R"},
        "PUT /api/provider-inquiries/{key}/assignment": {"provider_inquiries": "U", "audit_events": "C"},
        "PUT /api/provider-inquiries/{key}/reply": {"provider_inquiries": "U"},
    },
    "test_chat_api.py::test_inquiry_titles_and_admin_only_sender_names": {
        "POST /api/inquiries": {"inquiries": "C"},
        "GET /api/inquiries": {"inquiries": "R", "portal_members": "R", "portal_member_profiles": "R"},
        "PUT /api/inquiries/{key}/reply": {"inquiries": "U"},
    },
    "test_quint_governance.py::test_read_history": {
        "POST /api/notifications": {"notices": "C"},
        "PUT /api/notifications/{key}/read": {"notice_reads": "C"},
        "GET /api/notifications/count": {"notices": "R", "notice_reads": "R"},
    },
    "test_required_messages.py::test_independent_notification_counts": {
        "GET /api/notifications": {"notices": "R", "notice_reads": "R"},
        "PUT /api/notifications/{key}/read": {"notice_reads": "C"},
    },
    "test_quint_governance.py::test_threshold_history": {
        "GET /api/invoke/{key:path}": {"alert_rules": "RU", "invocation_logs": "C"},
    },
    "test_member_profiles.py::test_profile_edits_filter_directory_and_audit": {
        "POST /api/members": {"portal_members": "C", "portal_member_profiles": "C"},
        "DELETE /api/members/{key}": {"portal_members": "RU"},
        "GET /api/me/profile": {"portal_member_profiles": "R"},
        "PATCH /api/me/profile": {"portal_member_profiles": "U", "audit_events": "C"},
        "GET /api/audit": {"audit_events": "R"},
    },
    "test_governance.py::test_alert_window_and_access_logs": {
        "PUT /api/alerts": {"alert_rules": "CRU"},
    },
    "test_credential_lifecycle.py::test_nested_token_lifetime": {
        "PUT /api/credential-limits/apis/{key}": {"credential_rules": "CRU"},
        "PUT /api/credential-limits/units/{key}": {"credential_rules": "CR"},
        "POST /api/credentials": {"credential_leases": "C"},
        "POST /api/credentials/{key}/token": {"credential_leases": "RU"},
    },
    "test_quint_grants.py::test_exchange_contract": {
        "POST /api/credentials": {"api_keys": "C"},
        "POST /api/credentials/{key}/rotate": {"api_keys": "RU"},
        "POST /api/auth/token": {"api_keys": "R"},
    },
    "test_required_audit_scope.py::test_department_audit_uses_hierarchy_at_call_time": {
        "GET /api/invoke/{key:path}": {"invocation_logs": "C", "invocation_units": "C"},
        "GET /api/access-logs": {"invocation_logs": "R", "invocation_units": "R"},
    },
}


def model_operations():
    directory = ROOT / "tests/formal/tables"
    operations = {}
    for path in sorted(directory.glob("*.qnt")):
        declaration = re.search(
            r"^\s*pure val crud(?:\s*:\s*Set\[str\])?\s*=\s*Set\(([^)]*)\)", path.read_text(), re.M
        )
        assert declaration, f"{path}: アプリに許されたCRUDがありません"
        letters = json.loads("[" + declaration[1] + "]")
        assert set(letters) <= set("CRUD") and len(set(letters)) == len(letters), path
        operations[path.stem] = set(letters)
    assert set(operations) == set(Base.metadata.tables) | {"alembic_version"}
    assert not operations["alembic_version"]
    return operations


def snapshot(database=None):
    rows = {}
    with (database or engine()).connect() as connection:
        for table in Base.metadata.sorted_tables:
            records = connection.execute(select(table)).mappings()
            rows[table.name] = {
                tuple(row[column] for column in table.primary_key): dict(row) for row in records
            }
        rows["alembic_version"] = {
            version: (version,)
            for version in connection.exec_driver_sql(
                "SELECT version_num FROM alembic_version"
            ).scalars()
        }
    return rows


def changes(previous, current):
    diff = set()
    if current.keys() - previous.keys():
        diff.add("C")
    if previous.keys() - current.keys():
        diff.add("D")
    if any(current[key] != previous[key] for key in current.keys() & previous.keys()):
        diff.add("U")
    return diff


class Observation:
    def __init__(self, allowed):
        self.allowed = allowed
        self.records = defaultdict(set)
        self.api_expectations = {}

    @pytest.fixture(autouse=True)
    def observe(self, request, portal, monkeypatch):
        node, _, case_id = request.node.nodeid.partition("[")
        self.api_expectations[node] = request.function.__doc__
        contracts = CONTRACTS[node.removeprefix(BACKEND)]
        patterns = {route: compile_path(route.split(" ", 1)[1])[0] for route in contracts}
        send = portal.send

        def observe_request(http, **kwargs):
            route = next(
                (
                    key
                    for key, pattern in patterns.items()
                    if key.startswith(http.method + " ") and pattern.fullmatch(http.url.path)
                ),
                None,
            )
            if route is None:
                return send(http, **kwargs)
            previous = snapshot()
            reads = set()

            def authorize(action, table, column, database, source):
                if action == sqlite3.SQLITE_READ:
                    reads.add(table)
                return sqlite3.SQLITE_OK

            def install(connection, record, proxy):
                connection.set_authorizer(authorize)

            def remove(connection, record):
                if connection is not None:
                    connection.set_authorizer(None)

            db = engine()
            event.listen(db, "checkout", install)
            event.listen(db, "checkin", remove)
            try:
                response = send(http, **kwargs)
            finally:
                event.remove(db, "checkout", install)
                event.remove(db, "checkin", remove)
            current = snapshot()
            check_rows(previous, current)
            if route.endswith("/transfer") and response.is_success:
                check_transfer(
                    previous,
                    current,
                    http.url.path.split("/")[-2],
                    json.loads(http.content)["destination"],
                )
            if route.startswith("PUT /api/credential-limits/") and response.is_success:
                resource, identity = http.url.path.split("/")[-2:]
                key = {"units": "unit/", "apis": "api/"}[resource] + identity
                value = current["credential_rules"][(key,)]["limit_minutes"]
                assert value == json.loads(http.content)["max_minutes"]
                assert value is None or value <= response.json()["inherited_minutes"]
            for table in previous:
                writes = changes(previous[table], current[table])
                observed = writes | ({"R"} if table in reads else set())
                assert observed <= self.allowed[table], (route, table, observed, self.allowed[table])
                denied_log = (
                    route == "GET /api/invoke/{key:path}"
                    and response.status_code == 429
                    and table in {"audit_events", "invocation_logs", "invocation_units"}
                )
                if denied_log:
                    assert writes == {"C"}, (route, table, writes)
                elif not response.is_success or contracts[route].get(table) == "":
                    assert not writes, (route, response.status_code, table, writes)
                if table in contracts[route]:
                    key = (node, case_id.removesuffix("]"), route, table, response.status_code)
                    self.records[key].update(observed)
            return response

        monkeypatch.setattr(portal, "send", observe_request)

    def report(self):
        options = tomllib.loads((ROOT / "pyproject.toml").read_text())["tool"]["pytest"]["ini_options"]
        requirements, errors = catalog(ROOT, [*options["testpaths"], AWS])
        assert not errors, errors
        by_node = defaultdict(set)
        policy_cases = {
            Path(requirement.path).stem: sorted(
                {
                    target
                    for condition in requirement.conditions
                    for observation in condition.observations
                    if observation.method == "Quint"
                    for target in observation.targets
                }
            )
            for requirement in REQUIREMENTS
        }
        assert policy_cases.keys() == requirements.keys()
        for title, checks in requirements.items():
            for check in checks:
                by_node[check.node].add(title)
        actual = defaultdict(set)
        totals = defaultdict(set)
        evidence = defaultdict(list)
        for (node, case, route, table, status), ops in sorted(self.records.items()):
            referenced = {
                title: policy_cases[title]
                for title in sorted(by_node[node] | by_node[f"{node}[{case}]"])
                if case not in CASES or case in policy_cases[title]
            }
            assert referenced, f"{node}[{case}]: 受入テストを参照する要件がありません"
            if 200 <= status < 300:
                actual[node, route, table].update(ops)
                totals[table].update(ops)
            evidence[table].append(
                dict(
                    test=node,
                    case=case or None,
                    quint_case=case if case in CASES else None,
                    requirements=referenced,
                    api_expectation=self.api_expectations[node],
                    route=route,
                    status=status,
                    observed=sorted(ops),
                )
            )
        for name, routes in CONTRACTS.items():
            for route, tables in routes.items():
                for table, needed in tables.items():
                    assert set(needed) <= actual[BACKEND + name, route, table] and any(
                        key[0] == BACKEND + name and key[2:4] == (route, table) for key in self.records
                    ), (name, route, table, needed, actual[BACKEND + name, route, table])
        for table, allowed in self.allowed.items():
            assert allowed == totals[table], (table, allowed, totals[table])
        return {
            table: {
                "allowed": sorted(allowed),
                "table_model": f"tests/formal/tables/{table}.qnt",
                "observations": evidence[table],
            }
            for table, allowed in self.allowed.items()
        }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    observation = Observation(model_operations())
    result = pytest.main(["-q", *(BACKEND + node for node in CONTRACTS)], plugins=[observation])
    if result:
        raise SystemExit(result)
    report = observation.report()
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n")


if __name__ == "__main__":
    main()
