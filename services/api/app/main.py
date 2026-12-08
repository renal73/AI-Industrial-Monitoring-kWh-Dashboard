"""FastAPI application entry point."""
from __future__ import annotations

import logging

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.api.v1.routes import (
    admin_backup,
    admin_export,
    admin_rules,
    admin_users,
    ai,
    alarms,
    auth,
    health,
    internal,
    panels,
)
from app.core.config import settings

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(name)s :: %(message)s",
)
log = logging.getLogger("ioa.api")

app = FastAPI(
    title=settings.app_name,
    version="0.1.0",
    docs_url="/docs" if settings.app_env != "production" else None,
    redoc_url=None,
    openapi_url="/openapi.json" if settings.app_env != "production" else None,
)

# The browser talks to Next.js on a different origin during development.
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["*"],
)


@app.exception_handler(Exception)
async def unhandled(request: Request, exc: Exception):  # noqa: ANN001
    """Never leak a stack trace or a connection string to the client."""
    log.exception("unhandled error on %s %s", request.method, request.url.path)
    return JSONResponse(status_code=500, content={"detail": "Internal server error"})


for module in (
    auth,
    panels,
    alarms,
    ai,
    health,
    internal,
    admin_backup,
    admin_export,
    admin_users,
    admin_rules,
):
    app.include_router(module.router, prefix=settings.api_prefix)


@app.get("/")
def root():
    return {"service": settings.app_name, "api": settings.api_prefix}
