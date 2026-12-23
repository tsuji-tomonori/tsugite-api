"""一覧に表示する組織の確認済みの直接所属とリーダーだけを返す。"""

from typing import Annotated

from app.apis.organization.directory import roster
from app.core.config import local_demo, settings
from app.core.member_profiles import directory_profiles, excluded_directory_members
from app.core.metadata import BUILTIN_FIELDS, PROJECT
from app.core.workspace import configured_projects, retired_units, units
from app.dependencies import DB, User
from app.integrations.identity import identity_client
from app.outputs.unit_summaries import UnitSummaries, UnitSummary
from app.schemas.errors import domain_errors
from botocore.exceptions import BotoCoreError, ClientError
from fastapi import APIRouter, HTTPException, Query, Response
from fastapi.exceptions import RequestValidationError
from pydantic import StringConstraints
from sqlalchemy import select
from sqlalchemy.orm import Session
from tsugite_db.models import Affiliation

router = APIRouter()


#: 一覧に表示中の組織の直接所属人数とリーダーを確認する
@router.get(
    "/workspace/unit-summaries",
    response_model=UnitSummaries,
    responses=domain_errors(403, 404),
    operation_id="workspaceUnitSummaries",
)
def unit_summaries(
    actor: User,
    db: DB,
    response: Response,
    #: 表示中の部署またはプロジェクトの重複しない識別子（最大10件）
    keys: list[Annotated[str, StringConstraints(min_length=1, max_length=64)]] = Query(
        min_length=1, max_length=10
    ),
) -> UnitSummaries:
    if not actor.admin:
        raise HTTPException(403)
    if len(set(keys)) != len(keys):
        raise RequestValidationError(
            [
                {
                    "type": "value_error",
                    "loc": ("query", "keys"),
                    "msg": "同じ組織は一度だけ指定してください",
                }
            ]
        )
    tree = units(db)
    if any(tree.get(key, {}).get("kind") not in BUILTIN_FIELDS for key in keys):
        raise HTTPException(404, "対象の組織が見つかりません")

    response.headers["Cache-Control"] = "no-store"
    return {"units": summaries(db, keys)}


class IncompleteDirectory(ValueError):
    """外部の所属を最後まで確認できなかった。"""


def external_subjects(
    db: Session,
    pool: str,
    key: str,
    projects: list[str],
    *,
    prefixes: tuple[str, ...] = ("use-", "own-"),
    include_active_affiliations: bool = False,
) -> set[str]:
    """この組織に対応する既存グループをすべて読み、主体識別子だけを採取する。"""
    client = identity_client()
    subjects: set[str] = set()
    for project in projects:
        for prefix in prefixes:
            cursor: dict[str, str] = {}
            tokens: set[str] = set()
            while True:
                #: 利用者・グループの管理（Cognitoユーザープール） / グループの利用者を一覧
                page = client.list_users_in_group(UserPoolId=pool, GroupName=prefix + project, **cursor)
                users = page.get("Users")
                token = page.get("NextToken", "")
                if not isinstance(users, list) or not isinstance(token, str) or token in tokens:
                    raise IncompleteDirectory
                if token:
                    tokens.add(token)
                for user in users:
                    if not isinstance(user, dict) or not isinstance(user.get("Enabled"), bool):
                        raise IncompleteDirectory
                    if not user["Enabled"]:
                        continue
                    attributes = user.get("Attributes")
                    if not isinstance(attributes, list):
                        raise IncompleteDirectory
                    matches = [
                        entry.get("Value")
                        for entry in attributes
                        if isinstance(entry, dict) and entry.get("Name") == "sub"
                    ]
                    if len(matches) != 1 or not isinstance(matches[0], str) or not matches[0]:
                        raise IncompleteDirectory
                    subjects.add(matches[0])
                if not token:
                    break
                cursor = {"NextToken": token}
    deleted, assigned = excluded_directory_members(db, [(subject, key) for subject in subjects])
    result = {subject for subject in subjects - deleted if (subject, key) not in assigned}
    if include_active_affiliations:
        result.update(
            subject
            for subject in db.scalars(
                select(Affiliation.subject).where(
                    Affiliation.unit_id == key,
                    Affiliation.subject.in_(subjects - deleted),
                    Affiliation.active.is_(True),
                )
            )
        )
    return result


def external_groups(db: Session, keys: list[str]) -> dict[str, list[str]]:
    """廃止済みキーの現在の移管先にも、設定済みの外部所属を関連づける。"""
    grouped = {key: [] for key in keys}
    if not local_demo():
        retired = retired_units(db)
        for project in sorted(configured_projects()):
            current = retired.get(project, project)
            if current in grouped:
                grouped[current].append(project)
    return grouped


def summaries(db: Session, keys: list[str]) -> list[UnitSummary]:
    """閲覧を許可された現存組織について、同じ所属・リーダーの集計を返す。"""
    tree = units(db)
    _, roster_rows = roster(db, current_groups=True)
    direct = {key: [] for key in keys}
    for row in roster_rows:
        if row["unit_id"] in direct:
            direct[row["unit_id"]].append(row)
    profiles = directory_profiles(
        db, (row["subject"] for rows in direct.values() for row in rows if row["leader"])
    )
    groups = external_groups(db, [key for key in keys if tree[key]["kind"] == PROJECT])
    pool = settings().get("pool_id") if any(groups.values()) else None
    summary: list[UnitSummary] = []
    for key, rows in direct.items():
        subjects = {row["subject"] for row in rows}
        if projects := groups.get(key):
            try:
                if not pool:
                    raise IncompleteDirectory
                subjects.update(external_subjects(db, pool, key, projects))
            except BotoCoreError, ClientError, IncompleteDirectory:
                summary.append({"unit_id": key, "member_count": None, "leaders": None})
                continue
        labels = []
        for row in rows:
            if row["leader"]:
                profile = profiles.get(row["subject"])
                label = (profile.display_name or profile.full_name) if profile else None
                labels.append(label or "氏名未登録")
        summary.append(
            {
                "unit_id": key,
                "member_count": len(subjects),
                "leaders": sorted(labels),
            }
        )
    return summary
