
from datetime import datetime

from sqlalchemy import (
    Integer,
    String,
    Text,
    Float,
    DateTime,
    ForeignKey,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base


class BusinessImpact(Base):

    __tablename__ = "business_impacts"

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

    financial_impact: Mapped[int] = mapped_column(
        Integer, default=1
    )

    operational_impact: Mapped[int] = mapped_column(
        Integer, default=1
    )

    regulatory_impact: Mapped[int] = mapped_column(
        Integer, default=1
    )

    customer_impact: Mapped[int] = mapped_column(
        Integer, default=1
    )

    likelihood: Mapped[int] = mapped_column(
        Integer, default=1
    )

    risk_score: Mapped[float] = mapped_column(
        Float, default=1.0
    )

    risk_level: Mapped[str] = mapped_column(
        String(30), default="low"
    )

    assessment_notes: Mapped[str | None] = mapped_column(
        Text, nullable=True
    )

    assessed_by: Mapped[int] = mapped_column(
        ForeignKey("users.id"),
        nullable=False
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False
    )
