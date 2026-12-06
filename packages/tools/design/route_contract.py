"""実際のルート登録からOpenAPI非掲載の一操作に対応するスキーマを取得する。"""


def hidden_contract(route, method):
    from fastapi import APIRouter
    from fastapi.openapi.utils import get_openapi

    router = APIRouter()
    router.add_api_route(
        route.path,
        route.endpoint,
        methods=[method],
        dependencies=route.dependencies,
        response_model=route.response_model,
        responses=route.responses,
        status_code=route.status_code,
        openapi_extra=route.openapi_extra,
    )
    return get_openapi(title="design", version="1", routes=router.routes), router.routes
