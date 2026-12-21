"""組織一覧の人数は確認できた直接所属だけを管理者へ返す。"""

from types import SimpleNamespace

from botocore.exceptions import ClientError

from tests.support.catalog import headers

SUMMARY = "/api/workspace/unit-summaries"


def _unit(portal, admin, key, kind="department", parent=""):
    portal.put(
        "/api/workspace/units/" + key,
        headers=admin,
        json={"name": key, "kind": kind, "parent": parent},
    ).raise_for_status()


def _summaries(portal, actor, *keys):
    return portal.get(SUMMARY, headers=actor, params=[("keys", key) for key in keys])


def test_unit_summaries_uses_active_direct_memberships(portal):
    """配下・解除済み・削除済みを除き、兼務は所属ごとに一度。リーダーは名簿の表示名だけ。"""
    from sqlalchemy.orm import Session
    from tsugite_db.models import Affiliation, Member, MemberProfile
    from tsugite_db.session import engine

    admin, consumer = (headers(portal, role) for role in ("admin", "consumer"))
    for key, parent in (("work-parent", ""), ("work-child", "work-parent"), ("work-empty", "")):
        _unit(portal, admin, key, parent=parent)
    with Session(engine()) as db, db.begin():
        db.add(
            Member(
                subject="gone-unit-person",
                username="gone-unit-person",
                project="",
                role="consumer",
                deleted=True,
            )
        )
        db.add(MemberProfile(subject="unit-person", display_name="合成リーダー"))
        for subject, unit_id, active, leader in (
            ("unit-person", "work-parent", True, True),
            ("unit-person", "work-child", True, False),
            ("unnamed-unit-leader", "work-parent", True, True),
            ("unit-child-only", "work-child", True, False),
            ("unit-released", "work-parent", False, True),
            ("gone-unit-person", "work-parent", True, True),
        ):
            db.add(Affiliation(subject=subject, unit_id=unit_id, active=active, leader=leader, title=""))

    assert _summaries(
        portal, admin, "work-parent", "work-child", "work-empty"
    ).raise_for_status().json() == {
        "units": [
            {"unit_id": "work-parent", "member_count": 2, "leaders": ["合成リーダー", "氏名未登録"]},
            {"unit_id": "work-child", "member_count": 2, "leaders": []},
            {"unit_id": "work-empty", "member_count": 0, "leaders": []},
        ]
    }
    denied = _summaries(portal, consumer, "work-parent")
    assert denied.status_code == 403
    assert "合成リーダー" not in denied.text and "member_count" not in denied.text
    assert _summaries(portal, admin, "work-parent", "work-parent").status_code == 422
    assert _summaries(portal, admin, *[f"unit-{n}" for n in range(11)]).status_code == 422
    assert _summaries(portal, admin, "missing-unit").status_code == 404


def _identity(subject, *, enabled=True):
    return {
        "Username": subject,
        "Enabled": enabled,
        "Attributes": [{"Name": "sub", "Value": subject}],
    }


def test_unit_summaries_requires_complete_external_directory(portal, monkeypatch):
    """取得済みのページを重複排除して数え、途中で失敗した対象は部分件数を表示しない。"""
    from app.apis.organization import directory, unit_summaries
    from sqlalchemy.orm import Session
    from tsugite_db.models import Affiliation, Member
    from tsugite_db.session import engine

    admin = headers(portal, "admin")
    _unit(portal, admin, "caller-unit", kind="project")
    _unit(portal, admin, "other-unit", kind="project")
    _unit(portal, admin, "local-dept")
    with Session(engine()) as db, db.begin():
        db.add(
            Member(
                subject="stale-project", username="stale-project", project="caller-unit", role="consumer"
            )
        )
        db.add(
            Affiliation(
                subject="explicit-member", unit_id="caller-unit", active=True, leader=False, title=""
            )
        )
        db.add(
            Affiliation(
                subject="released-member", unit_id="caller-unit", active=False, leader=False, title=""
            )
        )

    monkeypatch.setattr(directory, "local_demo", lambda: False)
    monkeypatch.setattr(unit_summaries, "local_demo", lambda: False)
    monkeypatch.setattr(unit_summaries, "settings", lambda: {"pool_id": "synthetic"})
    monkeypatch.setattr(unit_summaries, "configured_projects", lambda: {"caller-unit", "other-unit"})
    monkeypatch.setattr(directory, "projects", lambda: ["caller-unit", "other-unit"])
    calls = []
    failure = ""

    def list_members(*, UserPoolId, GroupName, NextToken=""):
        calls.append((UserPoolId, GroupName, NextToken))
        assert UserPoolId == "synthetic" and GroupName in ("use-caller-unit", "own-caller-unit")
        if GroupName == "use-caller-unit" and not NextToken:
            return {
                "Users": [_identity("explicit-member"), _identity("remote-only")],
                "NextToken": "page-two",
            }
        if GroupName == "use-caller-unit":
            if failure == "throttled":
                raise ClientError({"Error": {"Code": "TooManyRequestsException"}}, "ListUsersInGroup")
            if failure == "partial":
                return {}
            if failure == "repeated":
                return {"Users": [], "NextToken": "page-two"}
            return {"Users": [_identity("second-remote"), _identity("disabled", enabled=False)]}
        return {"Users": [_identity("remote-only"), _identity("released-member")]}

    client = SimpleNamespace(list_users_in_group=list_members)
    monkeypatch.setattr(unit_summaries, "identity_client", lambda: client)
    assert _summaries(portal, admin, "caller-unit", "local-dept").raise_for_status().json() == {
        "units": [
            {"unit_id": "caller-unit", "member_count": 3, "leaders": []},
            {"unit_id": "local-dept", "member_count": 0, "leaders": []},
        ]
    }
    assert calls == [
        ("synthetic", "use-caller-unit", ""),
        ("synthetic", "use-caller-unit", "page-two"),
        ("synthetic", "own-caller-unit", ""),
    ]
    for failure in ("throttled", "partial", "repeated"):
        assert _summaries(portal, admin, "caller-unit", "local-dept").raise_for_status().json() == {
            "units": [
                {"unit_id": "caller-unit", "member_count": None, "leaders": None},
                {"unit_id": "local-dept", "member_count": 0, "leaders": []},
            ]
        }
