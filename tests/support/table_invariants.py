"""テーブル形式仕様のうち、コミット前後の行から判定できる不変条件を照合する。"""

import json
from collections import defaultdict
from itertools import pairwise

from app.core.workspace import configured_projects


def check_grants(rows):
    for row in rows.values():
        evidence = json.loads(row["submission"] or "{}")
        steps = evidence.get("steps", [])
        decisions = evidence.get("decisions", [])
        assert row["status"] in {"pending", "approved", "withdrawn", "revoked", "rejected"}
        if row["status"] == "pending" and evidence.get("flow"):
            # 逐次の承認段数と区別し、分岐で省いた段階もその前提が揃うまで通過させない。
            completed = set(evidence["completed"])
            assert len(completed) == len(decisions) and completed == {d["node"] for d in decisions}
            passed = set()
            ready = []
            for index, node in enumerate(evidence["flow"]):
                if set(node["after"]) <= passed:
                    if index in completed or index in evidence["skipped"]:
                        passed.add(index)
                    else:
                        ready.append(node["reviewer"])
            assert completed <= passed and ready and row["stage"] == ready[0]
        elif row["status"] == "pending" and steps:
            assert len(decisions) < len(steps) and row["stage"] == steps[len(decisions)]
        else:
            assert row["stage"] is None


def check_lease(row):
    assert row["issued"] < row["refresh_at"] <= row["expires"] and row["generation"] > 0


def check_profiles(before, after):
    for key, row in after["portal_members"].items():
        if before["portal_members"].get(key, {}).get("deleted"):
            assert row["deleted"]
        if row["deleted"]:
            profile = after["portal_member_profiles"][key]
            assert all(
                profile[field] is None
                for field in ("full_name", "display_name", "email", "email_synced_at")
            )
    for profile in after["portal_member_profiles"].values():
        assert not profile["email"] or profile["email_synced_at"] is not None


def check_releases(rows):
    releases = defaultdict(dict)
    for (asset, number), row in rows.items():
        releases[asset][number] = (row["digest"], json.loads(row["summary"])["note"])
    for versions in releases.values():
        ordered = sorted(versions)
        assert ordered == list(range(1, len(versions) + 1))
        assert all(versions[a] != versions[b] for a, b in pairwise(ordered))


def check_directory(rows):
    tree = json.loads(rows.get(("tree",), {}).get("units", "{}"))
    retired = json.loads(rows.get(("retired",), {}).get("units", "{}"))
    active = (tree.keys() | configured_projects()) - retired.keys()
    assert tree.keys().isdisjoint(retired)
    assert all(not target or target in active for target in retired.values())
    assert all(not unit["parent"] or unit["parent"] in active for unit in tree.values())
    return tree


def check_invocations(before, after, tree):
    for row in after["invocation_logs"].values():
        assert 100 <= row["status"] <= 599 and row["duration_ms"] >= 0
    for request, unit in after["invocation_units"]:
        assert (request,) in after["invocation_logs"] and unit
    for key in after["invocation_logs"].keys() - before["invocation_logs"].keys():
        row = after["invocation_logs"][key]
        project = row["project"]
        ancestors = set()
        while project:
            assert project not in ancestors
            ancestors.add(project)
            project = tree.get(project, {}).get("parent")
        assert all((row["request_id"], unit) in after["invocation_units"] for unit in ancestors)


def check_rows(before, after, requests=1):
    assert len(after["alembic_version"]) == 1 and after["alembic_version"] == before["alembic_version"]
    check_grants(after["access_rights"])
    for key, row in after["api_keys"].items():
        assert row["mode"] != "system" or row["kind"] == "shared"
        assert not before["api_keys"].get(key, {}).get("revoked") or row["revoked"]
    for row in after["credential_leases"].values():
        check_lease(row)
    for row in after["credential_rules"].values():
        assert row["limit_minutes"] is None or 1 <= row["limit_minutes"] <= 60
    for key, row in after["assets"].items():
        if row["removed_at"] is not None:
            assert not row["published"]
        if before["assets"].get(key, {}).get("removed_at") is not None:
            assert row["removed_at"] == before["assets"][key]["removed_at"]
    routes = after["asset_routes"]
    assert routes.keys() <= after["assets"].keys()
    assert len({row["slug"] for row in routes.values()}) == len(routes)
    for key, row in after["alert_rules"].items():
        assert row["calls"] >= 0 and ((row["window"] == -1) == (row["calls"] == 0))
        assert not row["stop"] or row["calls"] <= row["threshold"]
        prev = before["alert_rules"].get(key)
        if prev and row["window"] != prev["window"] and row["window"] != -1:
            assert 1 <= row["calls"] <= requests
    for key, row in after["inquiries"].items():
        assert bool(row["answer"]) == (row["answered_at"] is not None)
        previous = before["inquiries"].get(key)
        if previous:
            assert (row["subject"], row["question"]) == (previous["subject"], previous["question"])
            if previous["answer"]:
                assert row == previous or (
                    previous["awaiting_confirmation"]
                    and row
                    == {**previous, "awaiting_confirmation": False, "revision": previous["revision"] + 1}
                )
    for notice, subject in after["notice_reads"]:
        assert (notice,) in after["notices"] and subject
    for row in after["notices"].values():
        assert row["project"] and row["sender"] and row["title"] and row["body"]
    for row in after["audit_events"].values():
        assert row["actor"] and row["action"] and row["request_id"]
    check_profiles(before, after)
    check_releases(after["spec_releases"])
    tree = check_directory(after["directory_tree"])
    check_invocations(before, after, tree)


def check_transfer(before, after, source, target):
    for (subject, unit), membership in before["affiliations"].items():
        if unit == source:
            assert (subject, source) not in after["affiliations"]
            moved = after["affiliations"][subject, target]
            if membership["active"] or (subject, target) not in before["affiliations"]:
                assert moved == {**membership, "unit_id": target}
    for table, predicate in (
        ("access_rights", lambda r: r["status"] in ("approved", "pending")),
        ("alert_rules", lambda r: r["enabled"]),
    ):
        for key, row in before[table].items():
            if row["project"] == source and predicate(row):
                assert key not in after[table]
                matches = [
                    r
                    for r in after[table].values()
                    if r["project"] == target
                    and all(
                        r[col] == value for col, value in row.items() if col not in ("id", "project")
                    )
                ]
                assert len(matches) == 1, (table, key)
    old, new = ("unit/" + source,), ("unit/" + target,)
    if old in before["credential_rules"]:
        assert old not in after["credential_rules"]
        assert after["credential_rules"][new] == {**before["credential_rules"][old], "id": new[0]}
