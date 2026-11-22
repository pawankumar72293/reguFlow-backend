
from datetime import datetime

from sqlalchemy import (
    Integer,
    String,
    Text,
    DateTime,
    ForeignKey,
    func,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base


class RegulatoryChange(Base):

    __tablename__ = "regulatory_changes"

    __table_args__ = (
        UniqueConstraint(
            "old_version_id",
            "new_version_id",
            "change_index",
            name="uq_regulatory_change_version_index"
        ),
    )

    id: Mapped[int] = mapped_column(
        Integer, primary_key=True
    )

    organization_id: Mapped[int] = mapped_column(
        ForeignKey("organizations.id"),
        nullable=False,
        index=True
    )

    document_id: Mapped[int] = mapped_column(
        ForeignKey("regulatory_documents.id"),
        nullable=False,
        index=True
    )

    old_version_id: Mapped[int] = mapped_column(
        ForeignKey("document_versions.id"),
        nullable=False
    )

    new_version_id: Mapped[int] = mapped_column(
        ForeignKey("document_versions.id"),
        nullable=False
    )

    change_index: Mapped[int] = mapped_column(
        Integer, nullable=False
    )

    change_type: Mapped[str] = mapped_column(
        String(50), nullable=False
    )

    old_text: Mapped[str | None] = mapped_column(
        Text, nullable=True
    )

    new_text: Mapped[str | None] = mapped_column(
        Text, nullable=True
    )

    classification: Mapped[str | None] = mapped_column(
        String(100), nullable=True
    )

    summary: Mapped[str | None] = mapped_column(
        Text, nullable=True
    )

    compliance_impact: Mapped[str | None] = mapped_column(
        String(50), nullable=True
    )

    reason: Mapped[str | None] = mapped_column(
        Text, nullable=True
    )

    recommended_action: Mapped[str | None] = mapped_column(
        Text, nullable=True
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False
    )
