"""SQLAlchemy models: enquiries, CRM (contacts/leads), audit log, approval tokens.

SQLite by default for the MVP; set DATABASE_URL to a PostgreSQL URL for
production (add psycopg to requirements). Schema is created with
``Base.metadata.create_all``; Alembic migrations are deliberately deferred
until the schema stabilises (documented trade-off, same as BelegPilot).
"""

from __future__ import annotations

import os
from datetime import datetime, timezone

from sqlalchemy import (Boolean, DateTime, Float, ForeignKey, Integer, String,
                        Text, create_engine)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, sessionmaker


def _now() -> datetime:
    return datetime.now(timezone.utc)


class Base(DeclarativeBase):
    pass


class Enquiry(Base):
    __tablename__ = "enquiries"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    source_text: Mapped[str] = mapped_column(Text)
    status: Mapped[str] = mapped_column(String(32), default="pending")  # pending|approved|rejected
    intent: Mapped[str] = mapped_column(String(32), default="other")
    register: Mapped[str] = mapped_column(String(16), default="unknown")
    extraction_json: Mapped[str] = mapped_column(Text, default="{}")
    draft_text: Mapped[str] = mapped_column(Text, default="")
    guardrail_violations_json: Mapped[str] = mapped_column(Text, default="[]")
    injection_detected: Mapped[bool] = mapped_column(Boolean, default=False)
    lead_id: Mapped[int | None] = mapped_column(ForeignKey("leads.id"), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)
    decided_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class Contact(Base):
    __tablename__ = "contacts"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str | None] = mapped_column(String(200), nullable=True)
    company: Mapped[str | None] = mapped_column(String(200), nullable=True)
    email: Mapped[str | None] = mapped_column(String(200), nullable=True, index=True)
    phone: Mapped[str | None] = mapped_column(String(64), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)


class Lead(Base):
    __tablename__ = "leads"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    contact_id: Mapped[int] = mapped_column(ForeignKey("contacts.id"))
    enquiry_id: Mapped[int | None] = mapped_column(Integer, nullable=True, unique=True)
    title: Mapped[str] = mapped_column(String(300))
    service: Mapped[str | None] = mapped_column(String(64), nullable=True)
    budget_eur: Mapped[float | None] = mapped_column(Float, nullable=True)
    deadline: Mapped[str | None] = mapped_column(String(16), nullable=True)
    # Pipeline: new -> qualified -> in_progress -> won | lost
    status: Mapped[str] = mapped_column(String(32), default="new")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now, onupdate=_now)


class AuditLog(Base):
    __tablename__ = "audit_log"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    entity: Mapped[str] = mapped_column(String(64))
    entity_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    action: Mapped[str] = mapped_column(String(128))
    actor: Mapped[str] = mapped_column(String(64), default="system")  # human|agent|mcp|system
    detail_json: Mapped[str] = mapped_column(Text, default="{}")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)


class ApprovalToken(Base):
    """One-time token minted by a human approval; required by MCP write tools.

    Only the SHA-256 hash is stored. Tokens are single-use and bound to one
    enquiry, so a leaked token cannot be replayed for another write.
    """
    __tablename__ = "approval_tokens"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    token_hash: Mapped[str] = mapped_column(String(128), unique=True, index=True)
    enquiry_id: Mapped[int] = mapped_column(Integer)
    used_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)


def _default_database_url() -> str:
    # On Vercel only /tmp is writable and it is ephemeral per function
    # instance: demo state resets on cold starts/redeploys (by design for
    # the synthetic-data demo; set DATABASE_URL to a hosted Postgres for
    # anything persistent). Local/Docker behaviour is unchanged.
    if os.getenv("VERCEL"):
        return "sqlite:////tmp/anfragepilot.db"
    return "sqlite:///./anfragepilot.db"


DATABASE_URL = os.getenv("DATABASE_URL") or _default_database_url()
engine = create_engine(
    DATABASE_URL,
    connect_args={"check_same_thread": False} if DATABASE_URL.startswith("sqlite") else {},
)
SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False)


def init_db() -> None:
    Base.metadata.create_all(engine)
