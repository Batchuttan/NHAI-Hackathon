from typing import List

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.db.database import get_db
from app.models.document import Document
from app.models.finding import Finding
from app.models.project import Project
from app.models.user import User
from app.schemas.project import ProjectCounts, ProjectCreate, ProjectOut, ProjectUpdate
from app.services.auth_service import get_current_user, require_project_access
from app.services.demo_service import create_synthetic_demo_project

router = APIRouter(prefix="/projects", tags=["Projects"])


def _build_project_out(db: Session, project: Project) -> ProjectOut:
    docs = db.query(Document).filter(Document.project_id == project.id).all()
    findings = db.query(Finding).filter(Finding.project_id == project.id).all()

    counts = ProjectCounts(
        total_documents=len(docs),
        processed_documents=sum(1 for d in docs if d.processing_status == "completed"),
        total_pages=sum(d.page_count for d in docs),
        total_findings=len(findings),
        critical_findings=sum(1 for f in findings if f.severity == "CRITICAL"),
        major_findings=sum(1 for f in findings if f.severity == "MAJOR"),
        minor_findings=sum(1 for f in findings if f.severity == "MINOR"),
        advisory_findings=sum(1 for f in findings if f.severity == "ADVISORY"),
        pending_review_findings=sum(1 for f in findings if f.status in {"New", "Under Review"}),
    )
    out = ProjectOut.model_validate(project)
    out.counts = counts
    return out


@router.post("", response_model=ProjectOut, status_code=status.HTTP_201_CREATED)
def create_project(
    payload: ProjectCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    project = Project(**payload.model_dump(), owner_id=current_user.id)
    db.add(project)
    db.commit()
    db.refresh(project)
    return _build_project_out(db, project)


@router.get("", response_model=List[ProjectOut])
def list_projects(
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    q = db.query(Project)
    if current_user.role not in {"admin", "principal_expert"}:
        q = q.filter((Project.owner_id == current_user.id) | (Project.owner_id.is_(None)))
    projects = q.order_by(Project.created_at.desc()).offset(offset).limit(limit).all()
    return [_build_project_out(db, p) for p in projects]


@router.get("/{project_id}", response_model=ProjectOut)
def get_project(
    project_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    project = require_project_access(db, project_id, current_user)
    return _build_project_out(db, project)


@router.patch("/{project_id}", response_model=ProjectOut)
def update_project(
    project_id: str,
    payload: ProjectUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    project = require_project_access(db, project_id, current_user)
    for k, v in payload.model_dump(exclude_unset=True).items():
        setattr(project, k, v)
    db.commit()
    db.refresh(project)
    return _build_project_out(db, project)


@router.delete("/{project_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_project(
    project_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    project = require_project_access(db, project_id, current_user)
    db.delete(project)
    db.commit()


@router.post("/demo/seed", response_model=ProjectOut, status_code=status.HTTP_201_CREATED)
def seed_synthetic_demo(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Create and validate a clearly labeled synthetic demo DPR review project."""
    project, _ = create_synthetic_demo_project(db, owner_id=current_user.id)
    return _build_project_out(db, project)
