"""FastAPIアプリケーションを組み立てる。"""

import os
from pathlib import Path

from fastapi import Depends, FastAPI, HTTPException, Request
from fastapi.staticfiles import StaticFiles
from mangum import Mangum
from tsugite_logging import lambda_entry

from app.apis import catalog, chat, gateway, inquiries, tasks
from app.apis.governance import router as governance
from app.authorization.boundary import bind_routes, portal_access
from app.core.auth import demo_token
from app.core.config import local_demo, settings
from app.core.request_logs import install_request_logs
from app.dependencies import DB
from app.design_names import PortalAPI
from app.outputs.errors import InternalServerError
from app.outputs.portal import DemoToken, Health, PortalConfig
from app.schemas.errors import domain_errors


def create_app() -> FastAPI:
    app = PortalAPI(
        title="継手API",
        version="0.1.0",
        responses={
            **domain_errors(403),
            500: {"model": InternalServerError, "description": "サーバー内部のエラー"},
        },
        docs_url=None,
        redoc_url=None,
        openapi_url="/api/openapi.json" if local_demo() else None,
    )

    install_request_logs(app)

    #: サービスの稼働状態を確認する
    @app.get("/api/health", responses={200: {"model": Health}})
    def health():
        return {"status": "ok"}

    #: ポータルのログイン設定を取得する
    @app.get("/api/config", responses={200: {"model": PortalConfig}})
    def config():
        cfg = settings()
        return {
            "demo": local_demo(),
            "domain": cfg.get("domain", ""),
            "identity_endpoint": cfg.get("issuer", "").rsplit("/", 1)[0],
            "client_id": cfg.get("portal_client", ""),
        }

    if local_demo():
        #: デモ利用者としてログインする
        @app.post("/api/demo/{persona}", responses={**domain_errors(404), 200: {"model": DemoToken}})
        def local_login(
            #: デモでログインする利用者名
            persona: str,
            request: Request,
            db: DB,
        ):
            if request.headers.get("origin") and request.headers["origin"] != str(
                request.base_url
            ).rstrip("/"):
                raise HTTPException(403)
            return {"access_token": demo_token(persona, db)}

    app.include_router(governance.router, prefix="/api")
    app.include_router(catalog.router, prefix="/api", dependencies=[Depends(portal_access)])
    app.include_router(chat.router, prefix="/api", dependencies=[Depends(portal_access)])
    app.include_router(inquiries.router, prefix="/api", dependencies=[Depends(portal_access)])
    app.include_router(tasks.router, prefix="/api", dependencies=[Depends(portal_access)])
    app.include_router(gateway.router, prefix="/api")
    static = Path(os.getenv("FRONTEND_DIST", "packages/frontend/dist"))
    if static.is_dir() and not os.getenv("AWS_LAMBDA_FUNCTION_NAME"):
        app.mount("/", StaticFiles(directory=static, html=True), name="portal")
    bind_routes(app)
    return app


app = create_app()
handler = lambda_entry(Mangum(app, lifespan="off"))
