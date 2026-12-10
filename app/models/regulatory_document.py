from datetime import datetime

from sqlalchemy import (
    Boolean,
    Integer,
    String,
    Text,
    DateTime,
    ForeignKey,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base


class RegulatoryDocument(Base):

    __tablename__ = "regulatory_documents"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)

    organization_id: Mapped[int] = mapped_column(
        ForeignKey("organizations.id"),
        nullable=False,
        index=True,
    )

    source_id: Mapped[int] = mapped_column(
        ForeignKey("regulatory_sources.id"),
        nullable=False,
        index=True,
    )

    external_doc_id: Mapped[str | None] = mapped_column(
        String(255), nullable=True, index=True
    )

    title: Mapped[str] = mapped_column(String(500), nullable=False)
    document_url: Mapped[str] = mapped_column(Text, nullable=False)
    document_type: Mapped[str] = mapped_column(String(50), default="html")
    storage_key: Mapped[str | None] = mapped_column(String(255), nullable=True)

    content: Mapped[str | None] = mapped_column(Text, nullable=True)
    content_hash: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    version_number: Mapped[int] = mapped_column(Integer, default=1, nullable=False)

    manual_review_required: Mapped[bool] = mapped_column(
        Boolean, default=False, nullable=False
    )
    review_reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    extracted_assets: Mapped[str | None] = mapped_column(Text, nullable=True)

    publication_date: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )

    fetched_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )
