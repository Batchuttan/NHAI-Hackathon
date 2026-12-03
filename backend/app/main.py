from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.routes import (
    auth,
    documents,
    findings,
    health,
    processing,
    projects,
    reports,
    validation,
)
from app.config import get_settings
from app.db.database import Base, SessionLocal, engine, ensure_schema_columns
from app.engines.rules_engine import ensure_default_rules
from app.services.auth_service import ensure_demo_user
from app.utils.logging import logger

settings = get_settings()


@asynccontextmanager
async def lifespan(_app: FastAPI):
    logger.info(f"Starting {settings.APP_NAME} v{settings.APP_VERSION}")
    Base.metadata.create_all(bind=engine)
    ensure_schema_columns()
    db = SessionLocal()
    try:
        ensure_default_rules(db)
        ensure_demo_user(db)
    finally:
        db.close()
    yield
    logger.info("Shutting down DPR Intelligence API")


app = FastAPI(
    title="DPR Intelligence API",
    description=(
        "AI-Assisted Detailed Project Report (DPR) Review & Validation Platform for National Highway Projects "
        "(NHAI Innovation Hackathon 8.0 Prototype). Provides deterministic cross-document consistency checking, "
        "technical schedule validation, evidence tracing, grounded RAG reference lookup, and expert review workflows."
    ),
    version=settings.APP_VERSION,
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

API_PREFIX = "/api"
app.include_router(health.router, prefix=API_PREFIX)
app.include_router(auth.router, prefix=API_PREFIX)
app.include_router(projects.router, prefix=API_PREFIX)
app.include_router(documents.router, prefix=API_PREFIX)
app.include_router(processing.router, prefix=API_PREFIX)
app.include_router(validation.router, prefix=API_PREFIX)
app.include_router(findings.router, prefix=API_PREFIX)
app.include_router(reports.router, prefix=API_PREFIX)


@app.get("/")
def root():
    return {
        "name": settings.APP_NAME,
        "subtitle": "AI-Assisted DPR Review & Validation Platform for Highway Projects",
        "docs": "/docs",
        "health": "/api/health",
    }
