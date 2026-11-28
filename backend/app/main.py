"""校园集市 FastAPI 应用入口：组装中间件、异常处理器、路由与静态托管。"""

from __future__ import annotations

import logging
import time
import uuid
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from app.api.auth_router import router as auth_router
from app.api.listings_router import router as listings_router
from app.api.matches_router import router as matches_router
from app.core.config import Settings, get_settings
from app.core.errors import AppError
from app.core.lock import GraphLock
from app.repositories.graph_repo import GraphRepository

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s [%(name)s] %(message)s",
)
logging.getLogger("neo4j.notifications").setLevel(logging.WARNING)
logger = logging.getLogger("campus_market")


def create_app(settings: Settings | None = None) -> FastAPI:
    cfg = settings or get_settings()

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        app.state.settings = cfg
        app.state.lock = GraphLock()
        app.state.repo = GraphRepository(cfg)
        logger.info("Campus Market API started (env=%s, neo4j=%s)", cfg.app_env, cfg.neo4j_uri)
        try:
            yield
        finally:
            app.state.repo.close()
            logger.info("Campus Market API shutdown: Neo4j driver closed")

    app = FastAPI(
        title=cfg.app_name,
        version="1.0.0",
        description="基于 Neo4j 图数据库的校园闲置物品交换系统后端接口",
        lifespan=lifespan,
        docs_url=None if cfg.is_production else "/docs",
        redoc_url=None if cfg.is_production else "/redoc",
    )

    # 仅允许配置白名单中的前端源跨域访问并携带会话 Cookie
    app.add_middleware(
        CORSMiddleware,
        allow_origins=list(cfg.cors_origins),
        allow_credentials=True,
        allow_methods=["GET", "POST", "PUT", "DELETE", "OPTIONS"],
        allow_headers=["Content-Type"],
    )

    @app.middleware("http")
    async def request_logging_middleware(request: Request, call_next):  # type: ignore[no-untyped-def]
        request_id = uuid.uuid4().hex[:10]
        request.state.request_id = request_id
        t0 = time.perf_counter()
        response = await call_next(request)
        elapsed_ms = round((time.perf_counter() - t0) * 1000, 2)
        response.headers["X-Request-Id"] = request_id
        response.headers["X-Response-Time-Ms"] = str(elapsed_ms)
        # 严格不记录口令、请求体与 Cookie 原文
        logger.info(
            "req=%s %s %s -> %s (%.2f ms)",
            request_id,
            request.method,
            request.url.path,
            response.status_code,
            elapsed_ms,
        )
        return response

    @app.exception_handler(AppError)
    async def handle_app_error(_request: Request, exc: AppError) -> JSONResponse:
        return JSONResponse(
            status_code=exc.status_code,
            content={"code": exc.code, "message": exc.message, "detail": exc.detail},
        )

    @app.exception_handler(RequestValidationError)
    async def handle_validation_error(
        _request: Request, exc: RequestValidationError
    ) -> JSONResponse:
        errors = exc.errors()
        if any(err.get("type") == "json_invalid" for err in errors):
            return JSONResponse(
                status_code=400,
                content={
                    "code": "BAD_REQUEST",
                    "message": "请求体不是合法的 JSON 格式",
                    "detail": None,
                },
            )
        field_errors = []
        for err in errors:
            loc = [str(part) for part in err.get("loc", ()) if part not in ("body", "query", "path")]
            field_errors.append(
                {
                    "field": ".".join(loc) if loc else "request",
                    "message": err.get("msg", "参数校验失败"),
                }
            )
        top_msg = field_errors[0]["message"] if field_errors else "请检查填写内容"
        return JSONResponse(
            status_code=422,
            content={
                "code": "VALIDATION_ERROR",
                "message": top_msg,
                "detail": field_errors,
            },
        )

    @app.exception_handler(Exception)
    async def handle_unexpected_error(request: Request, exc: Exception) -> JSONResponse:
        request_id = getattr(request.state, "request_id", uuid.uuid4().hex[:10])
        logger.exception("Unhandled error req=%s: %s", request_id, exc)
        # 不向客户端暴露堆栈或 Cypher 语句
        return JSONResponse(
            status_code=500,
            content={
                "code": "INTERNAL_ERROR",
                "message": "操作未生效，请重试",
                "detail": {"requestId": request_id},
            },
        )

    app.include_router(auth_router)
    app.include_router(listings_router)
    app.include_router(matches_router)

    # 可选静态前端托管（单进程或演示模式直接由 FastAPI 提供 SPA）
    if cfg.static_dir and cfg.static_dir.is_dir():
        assets_dir = cfg.static_dir / "assets"
        if assets_dir.is_dir():
            app.mount("/assets", StaticFiles(directory=str(assets_dir)), name="assets")
        index_html = cfg.static_dir / "index.html"

        @app.get("/{full_path:path}", include_in_schema=False)
        def serve_spa(full_path: str) -> FileResponse:
            candidate = cfg.static_dir / full_path  # type: ignore[operator]
            if full_path and candidate.is_file():
                return FileResponse(str(candidate))
            return FileResponse(str(index_html))

    return app


app = create_app()
