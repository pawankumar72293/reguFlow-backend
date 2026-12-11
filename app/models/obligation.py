
from datetime import datetime

from sqlalchemy import (
    Integer,
    String,
    Text,
    DateTime,
    ForeignKey,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base


class Obligation(Base):

    __tablename__ = "obligations"

    id: Mapped[int] = mapped_column(
        Integer,
        primary_key=True,
    )

    organization_id: Mapped[int] = mapped_column(
        ForeignKey("organizations.id"),
        nullable=False,
        index=True,
    )

    document_id: Mapped[int | None] = mapped_column(
        ForeignKey("documents.id"),
        nullable=True,
        index=True,
    )

    regulatory_document_id: Mapped[int | None] = mapped_column(
        ForeignKey("regulatory_documents.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )

    source_chunk_id: Mapped[int | None] = mapped_column(
        ForeignKey("document_chunks.id"),
        nullable=True,
    )

    title: Mapped[str] = mapped_column(
        String(500),
        nullable=False,
    )

    description: Mapped[str] = mapped_column(
        Text,
        nullable=False,
    )

    regulatory_reference: Mapped[str | None] = mapped_column(
        String(255),
        nullable=True,
    )

    responsible_department: Mapped[str | None] = mapped_column(
        String(150),
        nullable=True,
    )

    evidence_required: Mapped[str | None] = mapped_column(
        Text,
        nullable=True,
    )

    deadline_text: Mapped[str | None] = mapped_column(
        String(255),
        nullable=True,
    )

    priority: Mapped[str] = mapped_column(
        String(30),
        default="medium",
        nullable=False,
    )

    status: Mapped[str] = mapped_column(
        String(30),
        default="identified",
        nullable=False,
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )

    exact_source_text: Mapped[str] = mapped_column(
        Text,
        nullable=False,
    )

    confidence_score: Mapped[float | None] = mapped_column(
        nullable=True,
    )

    review_status: Mapped[str] = mapped_column(
        String(30),
        default="pending",
        nullable=False,
    )

    effective_date_text: Mapped[str | None] = mapped_column(
        String(255),
        nullable=True,
    )

    regulator_code: Mapped[str | None] = mapped_column(
        String(100),
        nullable=True,
    )

    jurisdiction: Mapped[str | None] = mapped_column(
        String(100),
        nullable=True,
    )

    source_reference_label: Mapped[str | None] = mapped_column(
        String(255),
        nullable=True,
    )

    ai_explanation: Mapped[str | None] = mapped_column(
        Text,
        nullable=True,
    )

    review_comment: Mapped[str | None] = mapped_column(
        Text,
        nullable=True,
    )

    reviewed_by_user_id: Mapped[int | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )

    reviewed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )
