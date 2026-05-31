import uuid
from datetime import datetime
from typing import Optional, List
from sqlalchemy import String, ForeignKey, Boolean, JSON, DateTime, func, Integer
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy.dialects.postgresql import UUID, JSONB

from app.domain.entities.base import Base, AuditMixin

class Tenant(Base, AuditMixin):
    __tablename__ = "tenants"
    __table_args__ = {"schema": "public"}

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    schema_name: Mapped[str] = mapped_column(String(63), unique=True, nullable=False, index=True)
    status: Mapped[str] = mapped_column(String(50), default="provisioning", nullable=False)  # provisioning, active, suspended
    subscription_tier: Mapped[str] = mapped_column(String(50), default="free", nullable=False)

    # Relationships
    mappings: Mapped[List["TenantUserMapping"]] = relationship(
        "TenantUserMapping",
        back_populates="tenant",
        cascade="all, delete-orphan"
    )


class GlobalUser(Base, AuditMixin):
    __tablename__ = "global_users"
    __table_args__ = {"schema": "public"}

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    email: Mapped[str] = mapped_column(String(255), unique=True, nullable=False, index=True)
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    is_superadmin: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)

    # Relationships
    tenant_mappings: Mapped[List["TenantUserMapping"]] = relationship(
        "TenantUserMapping",
        back_populates="global_user",
        cascade="all, delete-orphan"
    )


class TenantUserMapping(Base, AuditMixin):
    """Maps global users to their specific roles and IDs within tenant schemas."""
    __tablename__ = "tenant_user_mappings"
    __table_args__ = {"schema": "public"}

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    global_user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("public.global_users.id", ondelete="CASCADE"),
        nullable=False
    )
    tenant_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("public.tenants.id", ondelete="CASCADE"),
        nullable=False
    )
    # The actual user ID inside the tenant's schema
    tenant_scoped_user_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False)
    is_primary: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)

    # Relationships
    global_user: Mapped["GlobalUser"] = relationship("GlobalUser", back_populates="tenant_mappings")
    tenant: Mapped["Tenant"] = relationship("Tenant", back_populates="mappings")


class AuditLog(Base):
    """Centralized, immutable audit trail for tracking database operations across all schemas."""
    __tablename__ = "audit_logs"
    __table_args__ = {"schema": "public"}

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    tenant_id: Mapped[Optional[uuid.UUID]] = mapped_column(UUID(as_uuid=True), nullable=True, index=True)
    schema_name: Mapped[str] = mapped_column(String(63), nullable=False, index=True)
    table_name: Mapped[str] = mapped_column(String(63), nullable=False)
    action: Mapped[str] = mapped_column(String(10), nullable=False)  # INSERT, UPDATE, DELETE
    old_values: Mapped[Optional[dict]] = mapped_column(JSONB, nullable=True)
    new_values: Mapped[Optional[dict]] = mapped_column(JSONB, nullable=True)
    user_id: Mapped[Optional[uuid.UUID]] = mapped_column(UUID(as_uuid=True), nullable=True)
    timestamp: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
        index=True
    )
