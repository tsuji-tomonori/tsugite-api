"""運用アラートを取得・更新する。"""

from datetime import UTC, datetime
from time import time
from uuid import uuid4

from app.core.catalog import event, record, right_id
from app.core.diagnostics import UsageLimitExceeded
from app.dependencies import DB, User
from app.outputs.common import Identifier
from app.schemas.alerts import Rule, RuleResult
from app.schemas.errors import domain_errors
from fastapi import APIRouter, HTTPException, Request
from sqlalchemy import Integer, String, and_, case, cast, func, literal, or_, select, update
from tsugite_db.models import Access, AccessLog, AlertRule, Asset, Notice

router = APIRouter()


#: 呼び出し件数の通知・停止条件を設定する
@router.put(
    "/alerts",
    responses={
        **domain_errors(403),
        200: {"model": Identifier, "description": "保存した監視ルールの識別子（id）"},
    },
)
def save_rule(data: Rule, request: Request, actor: User, db: DB):
    asset = record(db, data.asset_id)
    if not actor.admin and asset.owner not in actor.owners:
        raise HTTPException(403)
    key = right_id(asset.id, data.project, data.environment)
    if not db.scalar(
        select(Access.id)
        .where(
            Access.asset_id == asset.id,
            Access.project == data.project,
            Access.environment == data.environment,
        )
        .limit(1)
    ):
        raise HTTPException(422, "対象の利用申請がありません")
    row = db.get(AlertRule, key)
    if not row:
        row = AlertRule(id=key)
        db.add(row)
    for field, value in data.model_dump().items():
        setattr(row, field, value)
    row.calls, row.window = 0, -1
    row.observation_generation = uuid4().hex
    row.trigger_request_id = None
    row.trigger_window = None
    event(
        db,
        request,
        actor,
        asset,
        "alert.configure",
        data.project,
        data.environment,
        f"{data.minutes}分 / {data.threshold}件 / " + ("停止" if data.stop else "通知")
        if data.enabled
        else "ルール無効",
    )
    db.commit()
    return {"id": key}


#: 呼び出し件数の監視ルールを一覧する
@router.get("/alerts", responses={200: {"model": list[RuleResult]}})
def rules(actor: User, db: DB):
    observed_at = int(time())
    interval = AlertRule.minutes * 60
    current_window = cast(func.floor(literal(observed_at) / interval), Integer)
    correlation = AlertRule.observation_generation + ":" + cast(current_window, String)
    matching_scope = and_(
        AccessLog.asset_id == AlertRule.asset_id,
        AccessLog.project == AlertRule.project,
        AccessLog.environment == AlertRule.environment,
    )
    eligible = and_(
        AlertRule.observation_generation.is_not(None), AlertRule.observation_generation != ""
    )
    if not actor.admin:
        eligible = and_(eligible, Asset.owner.in_(actor.owners))
    # The list already reads the visible configuration rows. Probe the indexed log
    # identifiers only for eligible rows, without a second configuration scan.
    terminal = (
        select(AccessLog.status)
        .where(matching_scope, AccessLog.request_id == AlertRule.trigger_request_id)
        .correlate(AlertRule)
        .scalar_subquery()
    )
    rejection = (
        select(AccessLog.request_id)
        .where(
            matching_scope,
            AccessLog.period_rejection_ref == correlation,
            AccessLog.status == 429,
        )
        .correlate(AlertRule)
        .exists()
    )
    stmt = (
        select(
            AlertRule,
            Asset.name,
            Asset.owner,
            case(
                (and_(eligible, AlertRule.trigger_window == current_window), terminal),
                else_=None,
            ),
            case((eligible, rejection), else_=False),
        )
        .join(Asset, Asset.id == AlertRule.asset_id)
        .where(Asset.removed_at.is_(None))
    )
    if not actor.admin:
        stmt = stmt.where(or_(Asset.owner.in_(actor.owners), AlertRule.project.in_(actor.projects)))
    rows = db.execute(stmt.order_by(Asset.name, AlertRule.project)).all()
    result = []
    for rule, name, owner, status, rejected in rows:
        interval = 60 * rule.minutes
        window = observed_at // interval
        reached = rule.trigger_window == window and rule.trigger_request_id is not None
        observation = None
        if rule.observation_generation is not None and (actor.admin or owner in actor.owners):
            observation = {
                "threshold_notice_recorded": reached,
                "threshold_response_status": status if reached else None,
                "project_period_rejection_observed": rejected,
            }
        result.append(
            {
                **{k: getattr(rule, k) for k in Rule.model_fields},
                "name": name,
                "calls": rule.calls if rule.window == window else 0,
                "window_ends_at_utc": datetime.fromtimestamp((window + 1) * interval, UTC),
                "observation": observation,
            }
        )
    return result


class ObservedPeriodLimit(UsageLimitExceeded):
    """429記録を、判定に実際に使った同じルール世代に結び付ける。"""

    def __init__(self, key: str, generation: str, window: int):
        super().__init__("project_period_limit", "この期間の利用上限に達しました")
        self.key, self.generation, self.window = key, generation, window


def admit(db, request, actor, asset, project, env):
    key = right_id(asset.id, project, env)
    rule = db.get(AlertRule, key)
    if not rule or not rule.enabled:
        return
    window = int(time()) // (60 * rule.minutes)
    # Reserve the call before forwarding. Concurrent callers cannot both reserve the last admission.
    stmt = (
        update(AlertRule)
        .where(
            AlertRule.id == key,
            AlertRule.enabled.is_(True),
            AlertRule.minutes == rule.minutes,
            AlertRule.threshold == rule.threshold,
            AlertRule.stop == rule.stop,
            AlertRule.observation_generation == rule.observation_generation,
            or_(
                AlertRule.window != window,
                AlertRule.calls < AlertRule.threshold,
                AlertRule.stop.is_(False),
            ),
        )
        .values(window=window, calls=case((AlertRule.window != window, 1), else_=AlertRule.calls + 1))
        .returning(AlertRule.calls)
        .execution_options(synchronize_session=False)
    )
    calls = db.scalar(stmt)
    if calls is None:
        latest = db.get(AlertRule, key, populate_existing=True)
        if (
            latest is not None
            and latest.observation_generation is not None
            and latest.enabled
            and latest.stop
            and latest.window == int(time()) // (60 * latest.minutes)
            and latest.calls >= latest.threshold
        ):
            raise ObservedPeriodLimit(key, latest.observation_generation, latest.window)
        raise UsageLimitExceeded("project_period_limit", "この期間の利用上限に達しました")
    if calls == rule.threshold:
        note = f"{asset.name}（{env}）が{rule.minutes}分間の上限{calls}件に達しました。" + (
            "次の集計期間まで利用を停止します。" if rule.stop else "引き続き利用できます。"
        )
        db.add(
            Notice(
                sender="継手API", project=project, asset_id=asset.id, title="利用件数アラート", body=note
            )
        )
        event(db, request, actor, asset, "alert.trigger", project, env, note)
        if rule.observation_generation is not None:
            rule.trigger_request_id = request.state.request_id
            rule.trigger_window = window
