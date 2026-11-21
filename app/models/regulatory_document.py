
from datetime import datetime

from sqlalchemy import (
    Integer, String, Text, DateTime,
    ForeignKey, func
)
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base


class RegulatoryDocument(Base):

    __tablename__ = "regulatory_documents"

    id: Mapped[int] = mapped_column(
        Integer, primary_key=True
    )

    organization_id: Mapped[int] = mapped_column(
        ForeignKey("organizations.id"),
        nullable=False,
        index=True
    )

    source_id: Mapped[int] = mapped_column(
        ForeignKey("regulatory_sources.id"),
        nullable=False,
        index=True
    )

    title: Mapped[str] = mapped_column(
        String(500), nullable=False
    )

    document_url: Mapped[str] = mapped_column(
        Text, nullable=False
    )

    document_type: Mapped[str] = mapped_column(
        String(50), default="html"
    )

    content: Mapped[str | None] = mapped_column(
        Text, nullable=True
    )

    content_hash: Mapped[str] = mapped_column(
        String(64), nullable=False, index=True
    )

    publication_date: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )

    fetched_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False
    )
