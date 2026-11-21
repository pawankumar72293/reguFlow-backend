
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


class ControlTest(Base):

    __tablename__ = "control_tests"

    id: Mapped[int] = mapped_column(
        Integer,
        primary_key=True
    )

    organization_id: Mapped[int] = mapped_column(
        ForeignKey("organizations.id"),
        nullable=False,
        index=True
    )

    control_id: Mapped[int] = mapped_column(
        ForeignKey("controls.id"),
        nullable=False,
        index=True
    )

    tested_by: Mapped[int] = mapped_column(
        ForeignKey("users.id"),
        nullable=False
    )

    test_name: Mapped[str] = mapped_column(
        String(255),
        nullable=False
    )

    test_description: Mapped[str] = mapped_column(
        Text,
        nullable=False
    )

    test_result: Mapped[str] = mapped_column(
        String(30),
        default="pending",
        nullable=False
    )

    findings: Mapped[str | None] = mapped_column(
        Text,
        nullable=True
    )

    tested_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True
    )

    next_test_date: Mapped[date | None] = mapped_column(
        Date,
        nullable=True
    )

    review_status: Mapped[str] = mapped_column(
        String(30),
        default="pending",
        nullable=False
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False
    )
