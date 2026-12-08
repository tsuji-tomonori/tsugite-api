"""定期点検計画のHTTPエンドポイントと見本データを定義する。"""

from fastapi import Query

from sample_api.core.application import create_asset_app
from sample_api.core.database import SampleDatabase
from sample_api.schemas.common import MissingRecord
from sample_api.schemas.service_intervals import ServicePlan, ServicePlanCount, ServicePlanRange

db = SampleDatabase(
    "CREATE TABLE records (plan_id TEXT PRIMARY KEY, workshop TEXT NOT NULL, "
    "part_number TEXT NOT NULL, remaining_hours INTEGER NOT NULL)",
    [("M01", "整備一課", "BR-80", 12), ("M02", "整備二課", "VL-02", 220)],
)
app = create_asset_app(db, "定期点検計画", "設備の点検周期と次回交換までの残り運転時間を確認します。")


@app.get("/service-plans", summary="定期点検計画を一覧で取得")
def list_service_plans() -> list[ServicePlan]:
    return db.all(
        ServicePlan,
        "SELECT plan_id, workshop, part_number, remaining_hours FROM records ORDER BY plan_id",
    )


@app.get(
    "/service-plans/{plan_id}",
    summary="定期点検計画の明細を照会",
    responses={404: {"model": MissingRecord, "description": "該当なし"}},
)
def detail(plan_id: str) -> ServicePlan:
    return db.one(
        ServicePlan,
        "SELECT plan_id, workshop, part_number, remaining_hours FROM records WHERE plan_id = ?",
        plan_id,
    )


@app.get("/service-workshops", summary="定期点検計画を整備部署別に集計")
def by_workshop() -> list[ServicePlanCount]:
    return db.all(
        ServicePlanCount,
        "SELECT workshop, COUNT(*) AS count FROM records GROUP BY workshop ORDER BY workshop",
    )


@app.get("/upcoming-services", summary="交換までの運転時間が指定値以下の定期点検計画を取得")
def below_limit(maximum: int = Query(12, description="交換までの運転時間の上限")) -> list[ServicePlan]:
    return db.all(
        ServicePlan,
        "SELECT plan_id, workshop, part_number, remaining_hours FROM records WHERE remaining_hours <= ? ORDER BY remaining_hours, plan_id",
        maximum,
    )


@app.get("/service-interval-range", summary="交換までの運転時間の最小値と最大値を取得")
def remaining_hours_summary() -> ServicePlanRange:
    return db.one(
        ServicePlanRange,
        "SELECT MIN(remaining_hours) AS minimum_remaining_hours, "
        "MAX(remaining_hours) AS maximum_remaining_hours FROM records",
    )
