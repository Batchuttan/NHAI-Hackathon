import uuid
from datetime import datetime, timezone
from typing import Optional

from sqlalchemy import DateTime, Float, ForeignKey, Index, Integer, JSON, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.database import Base


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class ExtractedEntity(Base):
    __tablename__ = "extracted_entities"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    project_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("projects.id", ondelete="CASCADE"), nullable=False, index=True
    )
    document_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("documents.id", ondelete="CASCADE"), nullable=False, index=True
    )
    page_number: Mapped[int] = mapped_column(Integer, default=1, index=True)
    section: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    table_ref: Mapped[Optional[str]] = mapped_column(String(128), nullable=True)
    drawing_ref: Mapped[Optional[str]] = mapped_column(String(128), nullable=True)

    entity_type: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    subject_key: Mapped[Optional[str]] = mapped_column(String(128), nullable=True, index=True)
    attribute_name: Mapped[Optional[str]] = mapped_column(String(128), nullable=True)
    raw_value: Mapped[str] = mapped_column(String(255), nullable=False)
    normalized_value: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    unit: Mapped[Optional[str]] = mapped_column(String(32), nullable=True)
    snippet: Mapped[str] = mapped_column(Text, default="")
    confidence: Mapped[float] = mapped_column(Float, default=0.85)
    metadata_json: Mapped[dict] = mapped_column(JSON, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

    document = relationship("Document", back_populates="entities")

    __table_args__ = (
        Index("ix_entities_project_type_key", "project_id", "entity_type", "subject_key"),
    )


class ReferenceDocument(Base):
    __tablename__ = "reference_documents"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    issuing_organization: Mapped[str] = mapped_column(String(128), nullable=False)
    document_code: Mapped[str] = mapped_column(String(128), nullable=False, index=True)
    version_date: Mapped[str] = mapped_column(String(64), default="")
    filename: Mapped[str] = mapped_column(String(255), nullable=False)
    file_hash: Mapped[str] = mapped_column(String(64), default="", index=True)
    storage_path: Mapped[str] = mapped_column(String(512), nullable=False)
    page_count: Mapped[int] = mapped_column(Integer, default=0)
    is_authorized: Mapped[bool] = mapped_column(default=True, nullable=False)
    chunks_count: Mapped[int] = mapped_column(Integer, default=0)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

    chunks = relationship("ReferenceChunk", back_populates="reference_doc", cascade="all, delete-orphan")


class ReferenceChunk(Base):
    __tablename__ = "reference_chunks"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    reference_document_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("reference_documents.id", ondelete="CASCADE"), nullable=False, index=True
    )
    section: Mapped[str] = mapped_column(String(255), default="")
    clause_id: Mapped[Optional[str]] = mapped_column(String(128), nullable=True)
    page_number: Mapped[int] = mapped_column(Integer, default=1)
    content: Mapped[str] = mapped_column(Text, nullable=False)
    keywords_json: Mapped[list] = mapped_column(JSON, default=list)

    reference_doc = relationship("ReferenceDocument", back_populates="chunks")
