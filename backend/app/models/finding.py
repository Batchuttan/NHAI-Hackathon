import uuid
from datetime import datetime, timezone
from typing import Optional

from sqlalchemy import DateTime, Float, ForeignKey, Index, Integer, JSON, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.database import Base


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class Finding(Base):
    __tablename__ = "findings"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    finding_code: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    project_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("projects.id", ondelete="CASCADE"), nullable=False, index=True
    )
    validation_run_id: Mapped[Optional[str]] = mapped_column(
        String(36), ForeignKey("validation_runs.id", ondelete="SET NULL"), nullable=True
    )
    rule_code: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)

    severity: Mapped[str] = mapped_column(String(32), nullable=False, index=True)  # CRITICAL, MAJOR, MINOR, ADVISORY
    category: Mapped[str] = mapped_column(String(128), nullable=False, index=True)
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)

    source_document_id: Mapped[Optional[str]] = mapped_column(
        String(36), ForeignKey("documents.id", ondelete="SET NULL"), nullable=True
    )
    source_document_name: Mapped[str] = mapped_column(String(255), nullable=False)
    source_page: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    source_value: Mapped[str] = mapped_column(String(255), default="")

    related_document_id: Mapped[Optional[str]] = mapped_column(
        String(36), ForeignKey("documents.id", ondelete="SET NULL"), nullable=True
    )
    related_document_name: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    related_page: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    related_value: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)

    difference_summary: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    why_inconsistent: Mapped[str] = mapped_column(Text, default="")
    applicable_requirement: Mapped[str] = mapped_column(
        Text, default="Reference requirement unavailable — expert verification required."
    )
    reference_citation_json: Mapped[Optional[dict]] = mapped_column(JSON, nullable=True)
    suggested_action: Mapped[str] = mapped_column(Text, default="")
    ai_explanation: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    confidence: Mapped[float] = mapped_column(Float, default=0.85)
    status: Mapped[str] = mapped_column(
        String(32), default="New", index=True
    )  # New, Under Review, Accepted, Rejected, Resolved
    ai_notice: Mapped[str] = mapped_column(
        String(255), default="AI-generated finding — requires expert review."
    )

    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False
    )

    project = relationship("Project", back_populates="findings")
    validation_run = relationship("ValidationRun", back_populates="findings")
    evidences = relationship("Evidence", back_populates="finding", cascade="all, delete-orphan")
    review_actions = relationship("ReviewAction", back_populates="finding", cascade="all, delete-orphan")

    __table_args__ = (
        Index("ix_findings_project_sev_status", "project_id", "severity", "status"),
    )


class Evidence(Base):
    __tablename__ = "evidences"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    finding_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("findings.id", ondelete="CASCADE"), nullable=False, index=True
    )
    document_id: Mapped[Optional[str]] = mapped_column(
        String(36), ForeignKey("documents.id", ondelete="SET NULL"), nullable=True
    )
    document_name: Mapped[str] = mapped_column(String(255), nullable=False)
    role: Mapped[str] = mapped_column(String(32), default="primary")  # primary | comparison | reference
    chapter_section: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    page_number: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    table_number: Mapped[Optional[str]] = mapped_column(String(128), nullable=True)
    drawing_reference: Mapped[Optional[str]] = mapped_column(String(128), nullable=True)
    extracted_text: Mapped[str] = mapped_column(Text, nullable=False)
    extracted_value: Mapped[str] = mapped_column(String(255), default="")
    highlight_term: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    source_location: Mapped[str] = mapped_column(String(255), default="")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

    finding = relationship("Finding", back_populates="evidences")
