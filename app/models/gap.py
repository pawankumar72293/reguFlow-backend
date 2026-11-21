
from datetime import datetime, date

from sqlalchemy import (
    Integer, String, Text, Date, DateTime,
    ForeignKey, func
)
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base


class Gap(Base):

    __tablename__ = "gaps"

    id: Mapped[int] = mapped_column(
        Integer,
        primary_key=True
    )

    organization_id: Mapped[int] = mapped_column(
        ForeignKey("organizations.id"),
        nullable=False,
        index=True
    )

    obligation_id: Mapped[int] = mapped_column(
        ForeignKey("obligations.id"),
        nullable=False,
        index=True
    )

    control_id: Mapped[int | None] = mapped_column(
        ForeignKey("controls.id"),
        nullable=True
    )

    title: Mapped[str] = mapped_column(
        String(255),
        nullable=False
    )

    description: Mapped[str] = mapped_column(
        Text,
        nullable=False
    )

    severity: Mapped[str] = mapped_column(
        String(30),
        default="medium",
        nullable=False
    )

    status: Mapped[str] = mapped_column(
        String(30),
        default="open",
        nullable=False
    )

    assigned_department: Mapped[str | None] = mapped_column(
        String(150),
        nullable=True
    )

    identified_by: Mapped[int] = mapped_column(
        ForeignKey("users.id"),
        nullable=False
    )

    due_date: Mapped[date | None] = mapped_column(
        Date,
        nullable=True
    )

    resolved_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False
    )
