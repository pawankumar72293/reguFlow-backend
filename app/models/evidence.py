
from datetime import datetime

from sqlalchemy import (
    Integer, String, DateTime,
    ForeignKey, BigInteger, func
)
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base


class Evidence(Base):

    __tablename__ = "evidences"

    id: Mapped[int] = mapped_column(
        Integer, primary_key=True
    )

    organization_id: Mapped[int] = mapped_column(
        ForeignKey("organizations.id"),
        nullable=False,
        index=True
    )

    control_test_id: Mapped[int] = mapped_column(
        ForeignKey("control_tests.id"),
        nullable=False,
        index=True
    )

    uploaded_by: Mapped[int] = mapped_column(
        ForeignKey("users.id"),
        nullable=False
    )

    original_filename: Mapped[str] = mapped_column(
        String(255), nullable=False
    )

    storage_key: Mapped[str] = mapped_column(
        String(255), unique=True, nullable=False
    )

    content_type: Mapped[str] = mapped_column(
        String(150), nullable=False
    )

    file_size: Mapped[int] = mapped_column(
        BigInteger, nullable=False
    )

    sha256_hash: Mapped[str] = mapped_column(
        String(64), nullable=False
    )

    verification_status: Mapped[str] = mapped_column(
        String(30),
        default="pending",
        nullable=False
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False
    )
