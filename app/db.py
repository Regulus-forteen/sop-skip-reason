# -*- coding: utf-8 -*-
"""数据库连接与会话工厂。默认 SQLite（本机可跑测试），生产由环境变量提供 PostgreSQL DSN。"""
from __future__ import annotations

import os
from contextlib import contextmanager

from sqlalchemy import create_engine
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session, sessionmaker

from app.models import Base

DEFAULT_SQLITE = "sqlite+pysqlite:///:memory:"


def build_engine(url: str | None = None) -> Engine:
    dsn = url or os.environ.get("DATABASE_URL") or DEFAULT_SQLITE
    kwargs: dict = {"future": True}
    if dsn.startswith("sqlite"):
        kwargs["connect_args"] = {"check_same_thread": False}
    return create_engine(dsn, **kwargs)


def create_all(engine: Engine) -> None:
    """测试与本地联调用；生产走 Alembic 迁移。"""
    Base.metadata.create_all(engine)


def make_session_factory(engine: Engine) -> sessionmaker[Session]:
    return sessionmaker(bind=engine, expire_on_commit=False)


@contextmanager
def session_scope(factory: sessionmaker[Session]):
    session = factory()
    try:
        yield session
        session.commit()
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()
