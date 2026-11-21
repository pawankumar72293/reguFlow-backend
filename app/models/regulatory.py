
from datetime import datetime

from sqlalchemy import (
    String,
    Text,
    Boolean,
    Integer,
    DateTime,
    ForeignKey,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base


class Regulator(Base):
    __tablename__ = "regulators"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)

    name: Mapped[str] = mapped_column(
        String(150), nullable=False, unique=True
    )

    code: Mapped[str] = mapped_column(
        String(50), nullable=False, unique=True, index=True
    )

    country: Mapped[str] = mapped_column(
        String(100), nullable=False
    )

    website_url: Mapped[str | None] = mapped_column(
        String(500), nullable=True
    )

    description: Mapped[str | None] = mapped_column(
        Text, nullable=True
    )

    is_active: Mapped[bool] = mapped_column(
        Boolean, default=True, nullable=False
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )


class RegulatorySource(Base):
    __tablename__ = "regulatory_sources"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)

    regulator_id: Mapped[int] = mapped_column(
        ForeignKey("regulators.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )

    name: Mapped[str] = mapped_column(
        String(200), nullable=False
    )

    source_type: Mapped[str] = mapped_column(
        String(50), nullable=False
    )

    source_url: Mapped[str] = mapped_column(
        String(1000), nullable=False
    )

    is_active: Mapped[bool] = mapped_column(
        Boolean, default=True, nullable=False
    )

    last_checked_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )


class RegulatoryUpdate(Base):
    __tablename__ = "regulatory_updates"

    __table_args__ = (
        UniqueConstraint(
            "regulator_id",
            "external_id",
            name="uq_regulator_external_update",
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)

    regulator_id: Mapped[int] = mapped_column(
        ForeignKey("regulators.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )

    source_id: Mapped[int | None] = mapped_column(
        ForeignKey("regulatory_sources.id", ondelete="SET NULL"),
        nullable=True,
    )

    external_id: Mapped[str | None] = mapped_column(
        String(255), nullable=True
    )

    title: Mapped[str] = mapped_column(
        String(300), nullable=False
    )

    summary: Mapped[str | None] = mapped_column(
        Text, nullable=True
    )

    content_text: Mapped[str | None] = mapped_column(
        Text, nullable=True
    )

    update_type: Mapped[str] = mapped_column(
        String(50), nullable=False
    )

    status: Mapped[str] = mapped_column(
        String(50), default="new", nullable=False
    )

    source_url: Mapped[str] = mapped_column(
        String(1000), nullable=False
    )

    published_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )

    effective_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )
