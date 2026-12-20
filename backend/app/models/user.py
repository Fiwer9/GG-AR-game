from sqlalchemy import JSON, LargeBinary
from datetime import datetime
from sqlalchemy import String, Boolean, DateTime, ForeignKey, func, CheckConstraint
from sqlalchemy.orm import Mapped, mapped_column
from app.infrastructure.database.base import Base


class User(Base):
    __tablename__ = "users"
    __table_args__ = (
        CheckConstraint("deleted_at IS NULL OR NOT is_active", name="ck_users_deleted_inactive"),
        CheckConstraint("role IN ('employee', 'manager', 'admin')", name="ck_users_role"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    email: Mapped[str] = mapped_column(String(255), unique=True, nullable=False, index=True)
    password_hash: Mapped[str | None] = mapped_column(String(255))
    first_name: Mapped[str] = mapped_column(String(100), nullable=False)
    last_name: Mapped[str] = mapped_column(String(100), nullable=False)
    patronymic: Mapped[str | None] = mapped_column(String(100))
    department_id: Mapped[int | None] = mapped_column(ForeignKey("departments.id", ondelete="SET NULL"))
    office_id: Mapped[int | None] = mapped_column(ForeignKey("offices.id", ondelete="SET NULL"))
    role: Mapped[str] = mapped_column(String(30), nullable=False, default="employee", server_default="employee")
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True, server_default="true")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False)

    avatar: Mapped[dict | None] = mapped_column(JSON)
    reminders: Mapped[dict | None] = mapped_column(JSON)
    temporary_used: Mapped[bool] = mapped_column(server_default="false")
    temporary_until: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    reset_hash: Mapped[str | None] = mapped_column(String(64), unique=True)
    reset_until: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    token_version: Mapped[int] = mapped_column(server_default="0")
    goal: Mapped[dict | None] = mapped_column(JSON(none_as_null=True))
    photo_key: Mapped[str | None] = mapped_column(String(64), unique=True)
    photo_data: Mapped[bytes | None] = mapped_column(LargeBinary, deferred=True)
    deleted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
