# -*- coding: utf-8 -*-
from __future__ import annotations

import re
import uuid
from datetime import datetime

from sqlalchemy import (
    Boolean,
    DateTime,
    Integer,
    String,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


class Base(DeclarativeBase):
    """项目统一基类：业务表统一含 id/org_id/site_id/created_at/created_by/updated_at/deleted_at。"""


class TimestampMixin:
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False,
                                                 server_default=func.now())
    created_by: Mapped[str | None] = mapped_column(String(64), nullable=True)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False,
                                                 server_default=func.now(), onupdate=func.now())
    deleted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class TenantMixin:
    org_id: Mapped[str | None] = mapped_column(String(36), nullable=True, index=True)
    site_id: Mapped[str | None] = mapped_column(String(36), nullable=True, index=True)


CODE_PATTERN = re.compile(r"^[a-z][a-z_]*$")


def validate_code(code: str) -> str:
    """code 必须是唯一标识用的小写下划线串。DB 层用 UNIQUE，格式在应用层与迁移 CHECK 双保险。"""
    if not isinstance(code, str) or not CODE_PATTERN.match(code):
        raise ValueError(f"invalid skip reason code: {code!r}")
    return code


def utcnow() -> datetime:
    return datetime.now().astimezone()


def new_uuid() -> str:
    return str(uuid.uuid4())


class SopSkipReason(TenantMixin, TimestampMixin, Base):
    """SOP 步骤跳过原因编码表。

    code 唯一；首批 12 条，分 4 类（not_applicable 所在类别为 condition 等）。
    """

    __tablename__ = "sop_skip_reason"
    __table_args__ = (
        UniqueConstraint("code", name="uq_sop_skip_reason_code"),
        {"comment": "SOP 跳过原因编码表"},
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    code: Mapped[str] = mapped_column(String(48), nullable=False)
    label: Mapped[str] = mapped_column(String(64), nullable=False)
    category: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    sort_order: Mapped[int] = mapped_column(Integer, nullable=False, default=0)

    def __repr__(self) -> str:  # pragma: no cover - debug helper
        return f"<SopSkipReason {self.code}={self.label}>"
