
from datetime import datetime

from sqlalchemy import (
    Integer, String, Text, DateTime,
    ForeignKey, func
)
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base


class Control(Base):

    __tablename__ = "controls"

    id: Mapped[int] = mapped_column(
        Integer, primary_key=True
    )

    organization_id: Mapped[int] = mapped_column(
        ForeignKey("organizations.id"),
        nullable=False,
        index=True
    )

    policy_id: Mapped[int] = mapped_column(
        ForeignKey("policies.id"),
        nullable=False,
        index=True
    )

    name: Mapped[str] = mapped_column(
        String(255), nullable=False
    )

    description: Mapped[str] = mapped_column(
        Text, nullable=False
    )

    control_type: Mapped[str] = mapped_column(
        String(50), nullable=False
    )

    owner_department: Mapped[str | None] = mapped_column(
        String(150), nullable=True
    )

    testing_frequency: Mapped[str] = mapped_column(
        String(50), default="quarterly"
    )

    effectiveness: Mapped[str] = mapped_column(
        String(30), default="not_tested"
    )

    status: Mapped[str] = mapped_column(
        String(30), default="active"
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now()
    )
