from datetime import datetime
from typing import List, Optional

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Query
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.db.database import get_db
from app.models.document import Document
from app.models.job import ProcessingJob
from app.models.user import User
from app.schemas.document import DocumentStatusOut
from app.services.auth_service import get_current_user, require_project_access
from app.utils.rate_limit import rate_limit_expensive
from app.workers.celery_app import is_redis_broker_configured, process_document_task
from app.workers.document_worker import process_document_background, process_document_sync

router = APIRouter(tags=["Processing & Jobs"])


class ProcessingJobOut(BaseModel):
    id: str
    project_id: str
    document_id: Optional[str] = None
    job_type: str
    status: str
    progress: int
    current_stage: str
    pages_processed: int
    total_pages: int
    duration_ms: Optional[int] = None
    celery_task_id: Optional[str] = None
    error_message: Optional[str] = None
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


@router.post("/documents/{document_id}/process", response_model=DocumentStatusOut, dependencies=[Depends(rate_limit_expensive)])
def trigger_document_processing(
    document_id: str,
    background_tasks: BackgroundTasks,
    sync: bool = Query(default=False),
    auto_validate: bool = Query(default=False),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    doc = db.query(Document).filter(Document.id == document_id).first()
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found")
    require_project_access(db, doc.project_id, current_user)

    job = ProcessingJob(
        project_id=doc.project_id,
        document_id=doc.id,
        job_type="document_process",
        status="Queued",
        progress=5,
        current_stage="Queued for reprocessing",
    )
    db.add(job)
    db.commit()
    db.refresh(job)

    if sync:
        process_document_sync(db, doc.id, job_id=job.id, auto_validate=auto_validate)
        db.refresh(doc)
    else:
        doc.processing_status = "queued"
        doc.processing_progress = 5
        db.commit()
        if is_redis_broker_configured():
            task = process_document_task.delay(doc.id, job.id, auto_validate)
            job.celery_task_id = str(task.id)
            db.commit()
        else:
            background_tasks.add_task(process_document_background, doc.id, job.id, auto_validate)

    return DocumentStatusOut(
        id=doc.id,
        processing_status=doc.processing_status,
        processing_progress=doc.processing_progress,
        processing_error=doc.processing_error,
        page_count=doc.page_count,
        tables_detected=doc.tables_detected,
        images_detected=doc.images_detected,
        extracted_text_status=doc.extracted_text_status,
        last_processed_at=doc.last_processed_at,
    )


@router.get("/documents/{document_id}/status", response_model=DocumentStatusOut)
def get_document_status(
    document_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    doc = db.query(Document).filter(Document.id == document_id).first()
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found")
    require_project_access(db, doc.project_id, current_user)
    return DocumentStatusOut(
        id=doc.id,
        processing_status=doc.processing_status,
        processing_progress=doc.processing_progress,
        processing_error=doc.processing_error,
        page_count=doc.page_count,
        tables_detected=doc.tables_detected,
        images_detected=doc.images_detected,
        extracted_text_status=doc.extracted_text_status,
        last_processed_at=doc.last_processed_at,
    )


@router.get("/projects/{project_id}/jobs", response_model=List[ProcessingJobOut])
def list_project_jobs(
    project_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    require_project_access(db, project_id, current_user)
    return (
        db.query(ProcessingJob)
        .filter(ProcessingJob.project_id == project_id)
        .order_by(ProcessingJob.created_at.desc())
        .limit(50)
        .all()
    )


@router.get("/jobs/{job_id}", response_model=ProcessingJobOut)
def get_job_status(
    job_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    job = db.query(ProcessingJob).filter(ProcessingJob.id == job_id).first()
    if not job:
        raise HTTPException(status_code=404, detail="Processing job not found")
    require_project_access(db, job.project_id, current_user)
    return job


@router.post("/jobs/{job_id}/retry", response_model=ProcessingJobOut)
def retry_job(
    job_id: str,
    background_tasks: BackgroundTasks,
    sync: bool = Query(default=True),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    job = db.query(ProcessingJob).filter(ProcessingJob.id == job_id).first()
    if not job or not job.document_id:
        raise HTTPException(status_code=404, detail="Retryable document job not found")
    require_project_access(db, job.project_id, current_user)

    job.status = "Queued"
    job.progress = 5
    job.current_stage = "Retrying processing"
    job.error_message = None
    db.commit()

    if sync:
        process_document_sync(db, job.document_id, job_id=job.id)
    elif is_redis_broker_configured():
        task = process_document_task.delay(job.document_id, job.id, False)
        job.celery_task_id = str(task.id)
        db.commit()
    else:
        background_tasks.add_task(process_document_background, job.document_id, job.id, False)

    db.refresh(job)
    return job


@router.post("/jobs/{job_id}/cancel", response_model=ProcessingJobOut)
def cancel_job(
    job_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    job = db.query(ProcessingJob).filter(ProcessingJob.id == job_id).first()
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")
    require_project_access(db, job.project_id, current_user)
    if job.status in {"Completed", "Failed"}:
        raise HTTPException(status_code=400, detail=f"Cannot cancel job already in '{job.status}' state")
    job.status = "Cancelled"
    job.current_stage = "Cancelled by reviewer"
    db.commit()
    db.refresh(job)
    return job
