import logging
import os
from contextlib import asynccontextmanager, closing

import httpx
from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import JSONResponse
from langgraph.checkpoint.postgres.aio import AsyncPostgresSaver
from psycopg import Error as DatabaseError

from core.ingestion.objects import MAX_IMAGE, MAX_PDF
from core.retrieval.search import vector_store
from core.security.database import db
from core.security.identity import Denied
from core.workflow.state import RequestBusy
from services.api.admin import router as admin_router
from services.api.oauth import router as oauth_router
from services.api.requests import router as requests_router
from services.api.session import router as session_router
from services.inference.client import base_url

logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app):
    async with AsyncPostgresSaver.from_conn_string(os.environ["DATABASE_URL"]) as checkpointer:
        await checkpointer.setup()
        app.state.checkpointer = checkpointer
        yield


app = FastAPI(title="MaintiDoc", lifespan=lifespan)
app.include_router(oauth_router)
app.include_router(session_router)
app.include_router(requests_router)
app.include_router(admin_router)


@app.middleware("http")
async def bound_body(request: Request, call_next):
    limits = {"/api/requests": MAX_IMAGE + 100_000, "/api/admin/documents": MAX_PDF + 100_000}
    limit = limits.get(request.url.path, 65536)
    if request.method in {"POST", "PUT", "PATCH"}:
        size = request.headers.get("content-length")
        if size is None:
            return JSONResponse({"detail": "Taille de requête requise."}, status_code=411)
        if not size.isdecimal() or len(size) > 12 or int(size) > limit:
            return JSONResponse({"detail": "Requête trop volumineuse."}, status_code=413)
    return await call_next(request)


@app.exception_handler(Denied)
async def denied(_request, _exc):
    return JSONResponse({"detail": "Accès refusé."}, status_code=403)


@app.exception_handler(RequestBusy)
async def busy(_request, _exc):
    return JSONResponse({"detail": "Demande en cours de traitement."}, status_code=429)


@app.exception_handler(DatabaseError)
async def database_unavailable(_request, _exc):
    return JSONResponse({"detail": "Service temporairement indisponible."}, status_code=503)


@app.get("/api/health")
def health() -> dict:
    return {"status": "ok"}


@app.get("/api/ready")
def ready() -> dict:
    dependency = "postgres"
    try:
        with db() as connection:
            connection.execute("SELECT id FROM app_users LIMIT 1")
        dependency = "inference"
        with httpx.Client(timeout=4, trust_env=False) as client:
            client.get(base_url() + "/ready").raise_for_status()
        dependency = "qdrant"
        with closing(vector_store()) as vectors:
            vectors.get_collections()
    except Exception as error:  # noqa: BLE001 - report failures from any readiness dependency.
        logger.warning("Readiness %s: %s", dependency, type(error).__name__)
        raise HTTPException(503, "Dépendance indisponible.") from None
    return {"status": "ready"}
