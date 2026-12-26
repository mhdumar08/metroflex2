"""Ticket and simulated payments tables, sharing existing SQLAlchemy Base."""
from sqlalchemy import (
    Column, DateTime, ForeignKey, Integer, String, UniqueConstraint, CheckConstraint
)
from database import Base
# Ensure foreign-key target tables are registered on shared metadata.
from models import Station
from user_models import User

class Ticket(Base):
    __tablename__ = "tickets"
    id = Column(String(36), primary_key=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    booking_reference = Column(String(36), nullable=False)
    source_id = Column(Integer, ForeignKey("stations.id"), nullable=False)
    original_destination_id = Column(Integer, ForeignKey("stations.id"), nullable=False)
    destination_id = Column(Integer, ForeignKey("stations.id"), nullable=False)
    fare_type = Column(String(20), nullable=False)
    original_fare_paise = Column(Integer, nullable=False)
    current_fare_paise = Column(Integer, nullable=False)
    paid_fare_paise = Column(Integer, nullable=False)
    status = Column(String(20), nullable=False, default="issued")
    payment_provider = Column(String(20), nullable=False, default="simulated", server_default="simulated")
    version = Column(Integer, nullable=False, default=1)
    issued_at = Column(DateTime(timezone=True), nullable=False)
    expires_at = Column(DateTime(timezone=True), nullable=False)
    entered_at = Column(DateTime(timezone=True), nullable=True)
    exited_at = Column(DateTime(timezone=True), nullable=True)
    __table_args__ = (
        UniqueConstraint("user_id", "booking_reference", name="uq_ticket_booking_reference"),
        CheckConstraint("source_id != destination_id AND source_id != original_destination_id"),
        CheckConstraint("original_fare_paise >= 0 AND current_fare_paise >= 0 AND paid_fare_paise >= 0"),
        CheckConstraint("fare_type IN ('standard','discounted')"),
        CheckConstraint("status IN ('issued','entered','completed','cancelled','expired')"),
        CheckConstraint("version >= 1"),
        CheckConstraint("payment_provider IN ('simulated','razorpay_test')", name="ck_tickets_payment_provider"),
        CheckConstraint("expires_at > issued_at"),
    )

class Payment(Base):
    __tablename__ = "payments"
    id = Column(String(36), primary_key=True)
    ticket_id = Column(String(36), ForeignKey("tickets.id"), nullable=False, index=True)
    amount_paise = Column(Integer, nullable=False)
    kind = Column(String(20), nullable=False)
    status = Column(String(20), nullable=False)
    provider = Column(String(20), nullable=False)
    created_at = Column(DateTime(timezone=True), nullable=False)
    __table_args__ = (
        CheckConstraint("amount_paise >= 0"),
        CheckConstraint("kind IN ('booking','adjustment','refund')"),
        CheckConstraint("status IN ('succeeded','failed','pending')"),
        CheckConstraint("provider IN ('simulated','razorpay_test')", name="ck_payments_provider"),
    )
