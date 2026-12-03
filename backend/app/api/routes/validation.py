from typing import List

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException
from sqlalchemy.orm import Session

from app.db.database import get_db
from app.engines.rules_engine import ensure_default_rules
from app.models.document import Document
from app.models.job import ProcessingJob
from app.models.user import User
from app.models.validation import ValidationRule, ValidationRun
from app.schemas.validation import (
    ValidationRequest,
    ValidationRuleOut,
    ValidationRuleUpdate,
    ValidationRunOut,
)
from app.services.auth_service import get_current_user, require_project_access
from app.services.validation_service import execute_project_validation
from app.utils.rate_limit import rate_limit_expensive
from app.workers.celery_app import is_redis_broker_configured, run_validation_task
from app.workers.document_worker import process_document_sync

router = APIRouter(tags=["Validation"])


@router.post("/projects/{project_id}/validate", response_model=ValidationRunOut, dependencies=[Depends(rate_limit_expensive)])
def validate_project(
    project_id: str,
    background_tasks: BackgroundTasks,
    payload: ValidationRequest = ValidationRequest(),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    require_project_access(db, project_id, current_user)

    pending_docs = (
        db.query(Document)
        .filter(Document.project_id == project_id, Document.processing_status.in_(["queued", "parsing", "extracting"]))
        .all()
    )
    for d in pending_docs:
        process_document_sync(db, d.id)

    if payload.async_mode:
        job = ProcessingJob(
            project_id=project_id,
            document_id=None,
            job_type="validation",
            status="Queued",
            progress=10,
            current_stage=f"Queued {payload.module_name}",
        )
        db.add(job)
        db.commit()
        db.refresh(job)

        if is_redis_broker_configured():
            task = run_validation_task.delay(project_id, payload.module_name, job.id)
            job.celery_task_id = str(task.id)
            db.commit()
        else:
            background_tasks.add_task(execute_project_validation, db, project_id, payload.module_name)

        return ValidationRunOut(
            id=job.id,
            project_id=project_id,
            module_name=payload.module_name,
            status="queued",
            total_checks=0,
            passed_checks=0,
            warning_checks=0,
            failed_checks=0,
            na_checks=0,
            duration_ms=0,
            category_breakdown=[],
            created_at=job.created_at,
        )

    return execute_project_validation(db, project_id, module_name=payload.module_name)


@router.get("/projects/{project_id}/validations", response_model=List[ValidationRunOut])
def list_validations(
    project_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    require_project_access(db, project_id, current_user)
    return (
        db.query(ValidationRun)
        .filter(ValidationRun.project_id == project_id)
        .order_by(ValidationRun.created_at.desc())
        .all()
    )


@router.get("/validation-rules", response_model=List[ValidationRuleOut])
def list_validation_rules(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return ensure_default_rules(db)


@router.patch("/validation-rules/{rule_code}", response_model=ValidationRuleOut)
def update_validation_rule(
    rule_code: str,
    payload: ValidationRuleUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    ensure_default_rules(db)
    rule = db.query(ValidationRule).filter(ValidationRule.rule_code == rule_code).first()
    if not rule:
        raise HTTPException(status_code=404, detail="Validation rule not found")
    for k, v in payload.model_dump(exclude_unset=True).items():
        setattr(rule, k, v)
    db.commit()
    db.refresh(rule)
    return rule
