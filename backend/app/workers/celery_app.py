from celery import Celery

from app.config import get_settings

settings = get_settings()

broker_url = settings.CELERY_BROKER_URL or settings.REDIS_URL or "memory://"
result_backend = settings.CELERY_RESULT_BACKEND or settings.REDIS_URL or "cache+memory://"

celery_app = Celery(
    "dpr_intelligence",
    broker=broker_url,
    backend=result_backend,
)

celery_app.conf.update(
    task_serializer="json",
    result_serializer="json",
    accept_content=["json"],
    task_soft_time_limit=300,
    task_time_limit=360,
    task_acks_late=True,
    worker_prefetch_multiplier=1,
)


def is_redis_broker_configured() -> bool:
    url = (settings.CELERY_BROKER_URL or settings.REDIS_URL or "").strip()
    return url.startswith("redis://") or url.startswith("rediss://")


@celery_app.task(name="dpr.process_document", bind=True, max_retries=2, default_retry_delay=2)
def process_document_task(self, document_id: str, job_id: str | None = None, auto_validate: bool = False):
    from app.workers.document_worker import process_document_background

    try:
        process_document_background(document_id, job_id=job_id, auto_validate=auto_validate)
    except Exception as exc:
        raise self.retry(exc=exc)


@celery_app.task(name="dpr.run_validation", bind=True, max_retries=1, default_retry_delay=2)
def run_validation_task(self, project_id: str, module_name: str = "Full Validation", job_id: str | None = None):
    import time
    from app.db.database import SessionLocal
    from app.models.job import ProcessingJob
    from app.services.validation_service import execute_project_validation

    db = SessionLocal()
    job = db.query(ProcessingJob).filter(ProcessingJob.id == job_id).first() if job_id else None
    t0 = time.perf_counter()
    try:
        if job:
            job.status = "Processing"
            job.progress = 25
            job.current_stage = f"Running {module_name}"
            db.commit()

        run = execute_project_validation(db, project_id, module_name=module_name)

        if job:
            job.status = "Completed"
            job.progress = 100
            job.current_stage = f"Completed {module_name} ({run.total_checks} checks)"
            job.duration_ms = int((time.perf_counter() - t0) * 1000)
            db.commit()
        return {"validation_run_id": run.id, "total_checks": run.total_checks}
    except Exception as exc:
        if job:
            job.status = "Failed"
            job.current_stage = "Validation failed"
            job.error_message = str(exc)
            db.commit()
        raise self.retry(exc=exc)
    finally:
        db.close()
