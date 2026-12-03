from datetime import datetime
from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session, joinedload

from app.db.database import get_db
from app.models.finding import Finding
from app.models.review import ReviewAction
from app.models.user import User
from app.schemas.finding import FindingOut, FindingReviewRequest
from app.services.auth_service import get_current_user, require_project_access

router = APIRouter(tags=["Findings"])

ACTION_STATUS_MAP = {
    "mark_reviewed": "Under Review",
    "accept": "Accepted",
    "reject": "Rejected",
    "resolve": "Resolved",
}


@router.get("/projects/{project_id}/findings", response_model=List[FindingOut])
def list_project_findings(
    project_id: str,
    severity: Optional[str] = Query(default=None),
    category: Optional[str] = Query(default=None),
    status: Optional[str] = Query(default=None),
    document_name: Optional[str] = Query(default=None),
    min_confidence: Optional[float] = Query(default=None, ge=0.0, le=1.0),
    date_from: Optional[str] = Query(default=None),
    date_to: Optional[str] = Query(default=None),
    search: Optional[str] = Query(default=None),
    limit: int = Query(default=200, ge=1, le=500),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    require_project_access(db, project_id, current_user)
    q = (
        db.query(Finding)
        .options(joinedload(Finding.evidences), joinedload(Finding.review_actions))
        .filter(Finding.project_id == project_id)
    )
    if severity:
        q = q.filter(Finding.severity == severity.upper())
    if category:
        q = q.filter(Finding.category == category)
    if status:
        q = q.filter(Finding.status == status)
    if document_name:
        q = q.filter(
            (Finding.source_document_name == document_name)
            | (Finding.related_document_name == document_name)
        )
    if min_confidence is not None:
        q = q.filter(Finding.confidence >= min_confidence)
    if date_from:
        try:
            q = q.filter(Finding.created_at >= datetime.fromisoformat(date_from))
        except ValueError:
            pass
    if date_to:
        try:
            q = q.filter(Finding.created_at <= datetime.fromisoformat(date_to + "T23:59:59"))
        except ValueError:
            pass
    if search:
        like_term = f"%{search}%"
        q = q.filter(
            Finding.title.ilike(like_term)
            | Finding.description.ilike(like_term)
            | Finding.finding_code.ilike(like_term)
            | Finding.source_value.ilike(like_term)
        )
    return q.order_by(Finding.finding_code).offset(offset).limit(limit).all()


@router.get("/findings/{finding_id}", response_model=FindingOut)
def get_finding_detail(
    finding_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    finding = (
        db.query(Finding)
        .options(joinedload(Finding.evidences), joinedload(Finding.review_actions))
        .filter(Finding.id == finding_id)
        .first()
    )
    if not finding:
        raise HTTPException(status_code=404, detail="Finding not found")
    require_project_access(db, finding.project_id, current_user)
    return finding


@router.post("/findings/{finding_id}/review", response_model=FindingOut)
def review_finding(
    finding_id: str,
    payload: FindingReviewRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    finding = db.query(Finding).filter(Finding.id == finding_id).first()
    if not finding:
        raise HTTPException(status_code=404, detail="Finding not found")
    require_project_access(db, finding.project_id, current_user)

    prev_status = finding.status
    new_status = ACTION_STATUS_MAP.get(payload.action_type, prev_status)
    finding.status = new_status

    action = ReviewAction(
        finding_id=finding.id,
        reviewer_name=payload.reviewer_name or current_user.full_name,
        action_type=payload.action_type,
        previous_status=prev_status,
        new_status=new_status,
        comment=payload.comment,
    )
    db.add(action)
    db.commit()

    return get_finding_detail(finding_id, db, current_user)
