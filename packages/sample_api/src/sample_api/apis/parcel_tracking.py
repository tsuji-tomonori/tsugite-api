"""配送追跡のHTTPエンドポイントと見本データを定義する。"""

from fastapi import Query

from sample_api.core.application import create_asset_app
from sample_api.core.database import SampleDatabase
from sample_api.schemas.common import MissingRecord
from sample_api.schemas.parcel_tracking import Parcel, ParcelCount, ParcelTotal

db = SampleDatabase(
    "CREATE TABLE records (parcel TEXT PRIMARY KEY, status TEXT NOT NULL, weight_grams INTEGER NOT NULL)",
    [("JP17", "配送中", 750), ("JP21", "配達済み", 320)],
)
app = create_asset_app(db, "配送追跡", "送り状番号に対応する荷物の配送状況を照会します。")


@app.get("/parcels", summary="荷物を一覧で取得")
def list_parcels() -> list[Parcel]:
    return db.all(Parcel, "SELECT parcel, status, weight_grams FROM records ORDER BY parcel")


@app.get(
    "/parcels/{parcel}",
    summary="荷物の詳細を取得",
    responses={404: {"model": MissingRecord, "description": "該当なし"}},
)
def detail(parcel: str) -> Parcel:
    return db.one(Parcel, "SELECT parcel, status, weight_grams FROM records WHERE parcel = ?", parcel)


@app.get("/delivery-statuses", summary="配送状況ごとの荷物件数を集計")
def by_status() -> list[ParcelCount]:
    return db.all(
        ParcelCount, "SELECT status, COUNT(*) AS count FROM records GROUP BY status ORDER BY status"
    )


@app.get("/light-parcels", summary="重量（g）が上限以下の荷物を取得")
def below_limit(maximum: int = Query(750, description="重量（g）の上限")) -> list[Parcel]:
    return db.all(
        Parcel,
        "SELECT parcel, status, weight_grams FROM records WHERE weight_grams <= ? ORDER BY weight_grams, parcel",
        maximum,
    )


@app.get("/shipment-weight", summary="重量（g）の合計を取得")
def weight_grams_summary() -> ParcelTotal:
    return db.one(ParcelTotal, "SELECT SUM(weight_grams) AS total FROM records")
