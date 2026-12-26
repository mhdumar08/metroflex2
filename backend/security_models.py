"""Persistent, redacted security telemetry and fixed-window admission counters."""
from sqlalchemy import Column, DateTime, Integer, String, Index
from database import Base

class SecurityRateBucket(Base):
    __tablename__ = "security_rate_buckets"
    key = Column(String(64), primary_key=True)
    rule = Column(String(48), nullable=False)
    window_start = Column(DateTime(timezone=True), nullable=False)
    attempts = Column(Integer, nullable=False)
    updated_at = Column(DateTime(timezone=True), nullable=False, index=True)

class SecurityEvent(Base):
    __tablename__ = "security_events"
    id = Column(String(36), primary_key=True)
    request_id = Column(String(36), nullable=False)
    occurred_at = Column(DateTime(timezone=True), nullable=False, index=True)
    category = Column(String(24), nullable=False)
    severity = Column(String(12), nullable=False)
    outcome = Column(String(12), nullable=False)
    operation = Column(String(48), nullable=False)
    code = Column(String(80), nullable=False)
    actor_role = Column(String(16), nullable=False)
    actor_id = Column(Integer, nullable=True)
    client_ref = Column(String(20), nullable=False)
    account_ref = Column(String(20), nullable=True)
    status_code = Column(Integer, nullable=False)
    dedupe_key = Column(String(64), nullable=True, unique=True)
    __table_args__ = (
        Index("ix_security_events_category_time", "category", "occurred_at"),
        Index("ix_security_events_actor_time", "actor_role", "actor_id", "occurred_at"),
    )
