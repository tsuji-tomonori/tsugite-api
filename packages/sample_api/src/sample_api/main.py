"""商品別のFastAPIアプリをベースパスに割り当て、環境ごとのLambdaから呼び出す。"""

import os

from fastapi import FastAPI, Request, Response
from mangum import Mangum
from tsugite_logging import bind_identity, lambda_entry, parameters, write_event
from tsugite_logging.record import log_record

from sample_api.apis import (
    bundle_recipes,
    business_calendar,
    count_variances,
    counter_holds,
    emergency_dispatch,
    exchange_rates,
    library_loans,
    meeting_rooms,
    museum_collection,
    packing_cartons,
    parcel_tracking,
    pick_waves,
    power_meters,
    presale_quotas,
    purchase_orders,
    rail_services,
    receipt_inspections,
    return_grading,
    service_intervals,
    shelf_replenishment,
    store_directory,
    warehouse_stock,
    weather_stations,
    web_assortments,
)

PRODUCTS = {
    module.__name__.rsplit(".", 1)[1].replace("_", "-"): module.app
    for module in (
        warehouse_stock,
        parcel_tracking,
        exchange_rates,
        store_directory,
        purchase_orders,
        business_calendar,
        library_loans,
        weather_stations,
        meeting_rooms,
        rail_services,
        power_meters,
        museum_collection,
        web_assortments,
        bundle_recipes,
        pick_waves,
        presale_quotas,
        receipt_inspections,
        shelf_replenishment,
        service_intervals,
        counter_holds,
        packing_cartons,
        count_variances,
        emergency_dispatch,
        return_grading,
    )
}

app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)


@app.head("/", include_in_schema=False)
def publication_probe() -> Response:
    return Response(status_code=204)


for slug, product in PRODUCTS.items():
    app.mount("/" + slug, product)

# 既存の出品がベースパスなしで呼ぶ在庫照会を維持する。
app.mount("/", warehouse_stock.app)
adapter = Mangum(app, lifespan="off", api_gateway_base_path=os.getenv("SAMPLE_GATEWAY_PREFIX", "/"))


@app.middleware("http")
async def sample_access(request: Request, call_next):
    if "aws.event" not in request.scope:
        return await call_next(request)
    # Mangumが環境名を取り除くと、環境直下のパスは空になる。
    request.scope["path"] = request.scope["path"] or "/"
    event = request.scope["aws.event"]
    headers = request.headers
    gateway = event.get("requestContext", {})
    iam = gateway.get("authorizer", {}).get("iam", {})
    role = os.getenv("PORTAL_RUNTIME_ROLE", "")
    prefix, _, role_name = role.partition(":role/")
    trusted = bool(role_name) and iam.get("userArn", "").startswith(
        prefix.replace(":iam:", ":sts:") + ":assumed-role/" + role_name.rsplit("/", 1)[-1] + "/"
    )
    trace = (headers.get("x-tsugite-trace-id") if trusted else None) or gateway.get("requestId")
    subject = headers.get("x-tsugite-subject") if trusted else None
    bind_identity(trace, subject)
    result = await call_next(request)
    route = request.scope.get("route")
    prefix = request.scope.get("root_path", "")
    record = {
        **log_record(
            "http.access",
            source="sample",
            request_id=(headers.get("x-request-id") if trusted else None) or gateway.get("requestId"),
            actor_id=subject,
            method=request.method,
            route=prefix + getattr(route, "path", "") if route else None,
            status=result.status_code,
        ),
        "resource": getattr(route, "name", "unmatched"),
        "path_params": parameters(request.path_params.items(), request.path_params),
        "query_params": parameters(
            request.query_params.items(),
            {p.alias for p in getattr(getattr(route, "dependant", None), "query_params", [])},
        ),
    }
    failure = getattr(request.state, "failure", None)
    if failure is not None:
        record["message"] = request.state.error_message
    write_event(record, trace_id=trace, exception=failure)
    return result


@lambda_entry
def handler(event, context):
    return adapter(event, context)
