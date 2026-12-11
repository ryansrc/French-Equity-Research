"""Document, data-source and ingestion-run models (traceability core)."""

from __future__ import annotations

from datetime import date, datetime
from typing import Annotated, Optional
from uuid import UUID

from sqlalchemy import (
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, TimestampMixin, UUIDPk, UTCDateTime


class Document(Base, TimestampMixin):
    """An archived source document (annual report, press release, ...) with SHA256."""

    __tablename__ = "documents"
    __table_args__ = (
        UniqueConstraint("sha256", name="uq_documents_sha256"),
        CheckConstraint("char_length(sha256) = 64", name="ck_documents_sha256_len"),
    )

    id: Mapped[UUIDPk]
    company_id: Mapped[UUID] = mapped_column(
        ForeignKey("companies.id", ondelete="CASCADE"), nullable=False, index=True
    )
    source: Mapped[str] = mapped_column(String(40), nullable=False, index=True)  # amf | esef | data_gouv | insee | stooq | ...
    document_type: Mapped[str] = mapped_column(String(40), nullable=False)  # annual_report | semi_annual | press_release | ...
    title: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    document_url: Mapped[Optional[str]] = mapped_column(Text, nullable=True)  # original URL
    published_at: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    collected_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=text("now()"), nullable=False
    )
    raw_path: Mapped[Optional[str]] = mapped_column(Text, nullable=True)  # path in raw volume
    sha256: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    file_size: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    file_format: Mapped[Optional[str]] = mapped_column(String(20), nullable=True)  # xbrl | ixbrl | xhtml | pdf | csv
    meta: Mapped[Optional[dict]] = mapped_column(JSONB, nullable=True)

    company: Mapped["Company"] = relationship(back_populates="documents", lazy="selectin")
    facts: Mapped[list["FinancialFact"]] = relationship(
        back_populates="document", lazy="selectin"
    )

    def __repr__(self) -> str:  # pragma: no cover
        return f"<Document {self.document_type} {self.sha256[:12]}...>"


class DataSource(Base, TimestampMixin):
    """Registered external data source with reuse conditions and reliability."""

    __tablename__ = "data_sources"
    __table_args__ = (UniqueConstraint("name", name="uq_data_sources_name"),)

    id: Mapped[UUIDPk]
    name: Mapped[str] = mapped_column(String(80), nullable=False, index=True)
    base_url: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    reuse_policy: Mapped[Optional[str]] = mapped_column(Text, nullable=True)  # license / conditions
    reliability: Mapped[Optional[str]] = mapped_column(String(20), nullable=True)  # verified | partial | unverified
    last_collected_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True), nullable=True
    )

    def __repr__(self) -> str:  # pragma: no cover
        return f"<DataSource name={self.name!r} reliability={self.reliability}>"


class IngestionRun(Base, TimestampMixin):
    """Historical record of each collection execution (idempotency & replay)."""

    __tablename__ = "ingestion_runs"

    id: Mapped[UUIDPk]
    source: Mapped[str] = mapped_column(String(40), nullable=False, index=True)
    status: Mapped[str] = mapped_column(String(20), nullable=False)  # started | completed | failed | partial
    started_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=text("now()"), nullable=False
    )
    finished_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    records_processed: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    records_inserted: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    records_updated: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    error_message: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    details: Mapped[Optional[dict]] = mapped_column(JSONB, nullable=True)

    def __repr__(self) -> str:  # pragma: no cover
        return f"<IngestionRun source={self.source} status={self.status}>"
