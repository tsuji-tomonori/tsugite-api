"""閲覧権限のある範囲で商品への関心と利用人数を集計する。"""

import json
from datetime import UTC, datetime, timedelta

from app.apis.organization.directory import federated_members, roster
from app.apis.organization.members import pool
from app.core.catalog_activity import interest_scopes
from app.core.config import local_demo
from app.core.member_profiles import directory_accounts, directory_profiles
from app.core.workspace import ancestry, units
from app.dependencies import DB, User
from app.integrations.identity import identity_client
from app.outputs.interest import InterestReport
from app.schemas.errors import domain_errors
from botocore.exceptions import BotoCoreError, ClientError
from fastapi import APIRouter, HTTPException, Query
from sqlalchemy import case, distinct, func, select
from tsugite_db.models import Asset, CatalogActivity

router = APIRouter()
PAGE_SIZE = 25


def population(db, tree, unit):
    if not unit and not local_demo():
        #: 利用者・グループの管理（Cognitoユーザープール） / 登録人数を全ページから集計
        users = identity_client().get_paginator("list_users")
        total = 0
        for page in users.paginate(UserPoolId=pool()):
            subjects = {
                attr["Value"]
                for user in page["Users"]
                if user.get("Enabled", True)
                for attr in user["Attributes"]
                if attr["Name"] == "sub"
            }
            accounts = directory_accounts(db, subjects)
            total += sum(
                1 for subject in subjects if subject not in accounts or not accounts[subject].deleted
            )
        return total
    people, rows = roster(db, current_groups=True)
    if not unit:
        return len(people)
    rows.extend(federated_members(db, tree, unit, rows))
    return len({r["subject"] for r in rows if unit in ancestry(tree, [r["unit_id"]])})


#: 商品ごとの閲覧人数・回数とチャット検索の質問を確認する
@router.get(
    "/catalog-interest",
    responses={**domain_errors(403, 503), 200: {"model": InterestReport}},
)
def catalog_interest(
    actor: User,
    db: DB,
    #: 対象組織。全体はアスタリスクで指定する
    scope: str = "",
    #: 現在から遡る集計日数
    days: int = Query(30, ge=1, le=90),
    #: 明細を表示する商品識別子
    asset_id: str = "",
    #: 商品一覧の開始位置
    offset: int = Query(0, ge=0),
    #: 閲覧・検索履歴の開始位置
    detail_offset: int = Query(0, ge=0),
):
    tree = units(db)
    choices = interest_scopes(actor, tree)
    scope = scope or next(iter(choices), "")
    if scope not in choices:
        raise HTTPException(403, "この範囲の商品利用状況を閲覧する権限がありません")
    unit = "" if scope == "*" else scope
    end = datetime.now(UTC)
    start = end.replace(hour=0, minute=0, second=0, microsecond=0) - timedelta(days=days - 1)
    row = CatalogActivity
    period = [row.at >= start, row.at < end]
    members = [*period]
    if unit:
        members.append(row.units.contains("|" + unit + "|", autoescape=True))
    active = db.scalar(select(func.count(distinct(row.subject))).where(*members))
    try:
        registered = population(db, tree, unit)
    except (BotoCoreError, ClientError) as exc:
        raise HTTPException(503, "利用者数を取得できませんでした") from exc
    source = select(row).join(Asset, Asset.id == row.asset_id)
    if unit and tree[unit]["kind"] == "project":
        source = source.where(*period, Asset.owner == unit)
    else:
        source = source.where(*members)
    views = row.kind == "view"
    summary = (
        source.with_only_columns(
            Asset.id,
            Asset.name,
            func.count(case((views, 1))).label("views"),
            func.count(distinct(case((views, row.subject)))).label("visitors"),
            func.count(case((row.kind == "search", 1))).label("searches"),
        )
        .group_by(Asset.id, Asset.name)
        .order_by(Asset.name, Asset.id)
    )
    products = db.execute(summary.offset(offset).limit(PAGE_SIZE + 1)).mappings().all()
    history = (
        list(
            db.scalars(
                source.where(row.asset_id == asset_id)
                .order_by(row.at.desc(), row.id.desc())
                .offset(detail_offset)
                .limit(PAGE_SIZE + 1)
            )
        )
        if asset_id
        else []
    )
    accounts = directory_accounts(db, (item.subject for item in history))
    profiles = directory_profiles(db, (item.subject for item in history))
    details = []
    for item in history[:PAGE_SIZE]:
        account, profile = accounts.get(item.subject), profiles.get(item.subject)
        details.append(
            {
                "subject": item.subject,
                "name": (profile.display_name or profile.full_name if profile else "")
                or (account.username if account and not account.deleted else item.subject),
                "at": item.at.replace(tzinfo=UTC),
                "kind": item.kind,
                "projects": json.loads(item.projects),
                "question": item.question,
            }
        )
    return {
        "scopes": choices,
        "scope": scope,
        "start": start,
        "end": end,
        "registered": registered,
        "active": active,
        "product_count": (
            db.scalar(source.with_only_columns(func.count(distinct(row.asset_id))))
            if len(products) > PAGE_SIZE or (offset and not products)
            else offset + len(products)
        ),
        "history_count": (
            db.scalar(source.where(row.asset_id == asset_id).with_only_columns(func.count(row.id)))
            if len(history) > PAGE_SIZE or (detail_offset and not history and asset_id)
            else detail_offset + len(history)
        ),
        "products": products[:PAGE_SIZE],
        "more_products": len(products) > PAGE_SIZE,
        "history": details,
        "more_history": len(history) > PAGE_SIZE,
    }
