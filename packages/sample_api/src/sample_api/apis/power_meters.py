"""電力使用量のHTTPエンドポイントと見本データを定義する。"""

from fastapi import Query

from sample_api.core.application import create_asset_app
from sample_api.core.database import SampleDatabase
from sample_api.schemas.common import MissingRecord
from sample_api.schemas.power_meters import PowerMeter, PowerMeterCount, PowerMeterTotal

db = SampleDatabase(
    "CREATE TABLE records (meter_id TEXT PRIMARY KEY, site TEXT NOT NULL, kwh INTEGER NOT NULL)",
    [("M03", "工場", 85), ("M09", "事務所", 20)],
)
app = create_asset_app(db, "電力使用量", "電力計を設置場所や消費電力量（kWh）で検索します。")


@app.get("/meters", summary="電力計を一覧で取得")
def list_meters() -> list[PowerMeter]:
    return db.all(PowerMeter, "SELECT meter_id, site, kwh FROM records ORDER BY meter_id")


@app.get(
    "/meters/{meter_id}",
    summary="電力計の詳細を取得",
    responses={404: {"model": MissingRecord, "description": "該当なし"}},
)
def detail(meter_id: str) -> PowerMeter:
    return db.one(PowerMeter, "SELECT meter_id, site, kwh FROM records WHERE meter_id = ?", meter_id)


@app.get("/meter-sites", summary="設置場所ごとの電力計件数を集計")
def by_site() -> list[PowerMeterCount]:
    return db.all(
        PowerMeterCount, "SELECT site, COUNT(*) AS count FROM records GROUP BY site ORDER BY site"
    )


@app.get("/low-usage", summary="消費電力量（kWh）が上限以下の電力計を取得")
def below_limit(maximum: int = Query(85, description="消費電力量（kWh）の上限")) -> list[PowerMeter]:
    return db.all(
        PowerMeter,
        "SELECT meter_id, site, kwh FROM records WHERE kwh <= ? ORDER BY kwh, meter_id",
        maximum,
    )


@app.get("/energy-total", summary="消費電力量（kWh）の合計を取得")
def kwh_summary() -> PowerMeterTotal:
    return db.one(PowerMeterTotal, "SELECT SUM(kwh) AS total FROM records")
