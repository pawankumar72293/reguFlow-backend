
from datetime import datetime, date

from sqlalchemy import (
    Integer,
    String,
    Text,
    Date,
    DateTime,
    ForeignKey,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base


class CorrectiveAction(Base):

    __tablename__ = "corrective_actions"

    id: Mapped[int] = mapped_column(
        Integer, primary_key=True
    )

    organization_id: Mapped[int] = mapped_column(
        ForeignKey("organizations.id"),
        nullable=False,
        index=True
    )

    gap_id: Mapped[int] = mapped_column(
        ForeignKey("gaps.id"),
        nullable=False,
        index=True
    )

    assigned_to: Mapped[int | None] = mapped_column(
        ForeignKey("users.id"),
        nullable=True
    )

    created_by: Mapped[int] = mapped_column(
        ForeignKey("users.id"),
        nullable=False
    )

    title: Mapped[str] = mapped_column(
        String(255), nullable=False
    )

    description: Mapped[str] = mapped_column(
        Text, nullable=False
    )

    priority: Mapped[str] = mapped_column(
        String(30), default="medium"
    )

    status: Mapped[str] = mapped_column(
        String(30), default="pending"
    )

    due_date: Mapped[date] = mapped_column(
        Date, nullable=False
    )

    completion_notes: Mapped[str | None] = mapped_column(
        Text, nullable=True
    )

    completed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False
    )
