"""Separate, locally provisioned read-only administrator accounts."""
from sqlalchemy import Boolean, CheckConstraint, Column, DateTime, Integer, String, func
from database import Base

class AdminAccount(Base):
    __tablename__ = "admin_accounts"
    id = Column(Integer, primary_key=True)
    full_name = Column(String(100), nullable=False)
    email = Column(String(254), unique=True, nullable=False)
    password_hash = Column(String(160), nullable=False)
    is_active = Column(Boolean, nullable=False, default=True, server_default="true")
    session_version = Column(Integer, nullable=False, default=1, server_default="1")
    created_at = Column(DateTime(timezone=True), nullable=False, server_default=func.now())
    __table_args__ = (CheckConstraint("session_version >= 1", name="ck_admin_session_version"),)
