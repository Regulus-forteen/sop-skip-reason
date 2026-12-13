"""sop_skip_reason 编码表

Revision ID: 20261213_0001
Revises: 无（本单为独立新增表，接入客户项目时请把 down_revision 改为其当前 head）
Create Date: 2026-12-13

说明：
- 本迁移按客户约定的 PostgreSQL 16 书写：CHECK 使用 POSIX 正则运算符 ~，布尔默认值用 true。
  本地 SQLite 测试不执行本迁移，改用 SQLAlchemy metadata.create_all()，格式校验由应用层
  validate_code() 与 pytest 断言覆盖。
- code 唯一由 UNIQUE 约束保证；格式由 CHECK 保证，双保险。
"""
from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "20261213_0001"
down_revision = None
branch_labels = None
depends_on = None

TABLE = "sop_skip_reason"


def upgrade() -> None:
    op.create_table(
        TABLE,
        sa.Column("id", sa.String(length=36), primary_key=True),
        sa.Column("code", sa.String(length=48), nullable=False),
        sa.Column("label", sa.String(length=64), nullable=False),
        sa.Column("category", sa.String(length=32), nullable=False),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.text("true")),
        sa.Column("sort_order", sa.Integer(), nullable=False, server_default=sa.text("0")),
        sa.Column("org_id", sa.String(length=36), nullable=True),
        sa.Column("site_id", sa.String(length=36), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False,
                  server_default=sa.text("now()")),
        sa.Column("created_by", sa.String(length=64), nullable=True),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False,
                  server_default=sa.text("now()")),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
        sa.UniqueConstraint("code", name="uq_sop_skip_reason_code"),
        sa.CheckConstraint(r"code ~ '^[a-z][a-z_]*$'", name="ck_sop_skip_reason_code_format"),
        sa.CheckConstraint("category IN ('condition','resource','process','other')",
                           name="ck_sop_skip_reason_category"),
        comment="SOP 步骤跳过原因编码表",
    )
    op.create_index("ix_sop_skip_reason_category", TABLE, ["category"])
    op.create_index("ix_sop_skip_reason_org_id", TABLE, ["org_id"])
    op.create_index("ix_sop_skip_reason_site_id", TABLE, ["site_id"])


def downgrade() -> None:
    op.drop_index("ix_sop_skip_reason_site_id", table_name=TABLE)
    op.drop_index("ix_sop_skip_reason_org_id", table_name=TABLE)
    op.drop_index("ix_sop_skip_reason_category", table_name=TABLE)
    op.drop_table(TABLE)
