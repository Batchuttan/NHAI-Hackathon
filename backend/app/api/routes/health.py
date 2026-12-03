from fastapi import APIRouter, Depends
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.config import get_settings
from app.db.database import get_db
from app.services.ocr_service import get_ocr_status
from app.workers.celery_app import is_redis_broker_configured

router = APIRouter(tags=["Health"])
settings = get_settings()


@router.get("/health")
def health_check(db: Session = Depends(get_db)):
    db_ok = True
    try:
        db.execute(text("SELECT 1"))
    except Exception:
        db_ok = False

    ocr_info = get_ocr_status()
    return {
        "status": "healthy" if db_ok else "degraded",
        "app_name": settings.APP_NAME,
        "version": settings.APP_VERSION,
        "database_connected": db_ok,
        "ocr_available": ocr_info["available"],
        "ocr_detail": ocr_info,
        "llm_provider": settings.LLM_PROVIDER,
        "async_mode": "celery_redis" if is_redis_broker_configured() else "local_background_tasks",
    }
