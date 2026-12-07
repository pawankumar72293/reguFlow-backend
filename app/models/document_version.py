
from datetime import datetime

from sqlalchemy import (
    Integer, String, Text, DateTime,
    ForeignKey, func, UniqueConstraint
)
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base


class DocumentVersion(Base):

    __tablename__ = "document_versions"

    __table_args__ = (
        UniqueConstraint(
            "document_id",
            "version_number",
            name="uq_document_version_number"
        ),
        {"extend_existing": True},
    )

    id: Mapped[int] = mapped_column(
        Integer, primary_key=True
    )

    document_id: Mapped[int] = mapped_column(
        ForeignKey("regulatory_documents.id"),
        nullable=False,
        index=True
    )

    version_number: Mapped[int] = mapped_column(
        Integer, nullable=False
    )

    content: Mapped[str] = mapped_column(
        Text, nullable=False
    )

    content_hash: Mapped[str] = mapped_column(
        String(64), nullable=False
    )

    change_type: Mapped[str] = mapped_column(
        String(30), default="initial"
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False
    )
