"""Persisted passenger notification inbox; source transaction tables unchanged."""
from sqlalchemy import CheckConstraint, Column, DateTime, ForeignKey, Index, Integer, String, Text, UniqueConstraint, func
from database import Base
from user_models import User
from ticket_models import Ticket, Payment

class PassengerNotification(Base):
    __tablename__ = "passenger_notifications"
    id = Column(String(36), primary_key=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    event_key = Column(String(120), nullable=False)
    kind = Column(String(30), nullable=False)
    title = Column(String(100), nullable=False)
    message = Column(Text, nullable=False)
    ticket_id = Column(String(36), ForeignKey("tickets.id"), nullable=False)
    payment_id = Column(String(36), ForeignKey("payments.id"), nullable=True)
    occurred_at = Column(DateTime(timezone=True), nullable=False)
    created_at = Column(DateTime(timezone=True), nullable=False, server_default=func.now())
    read_at = Column(DateTime(timezone=True), nullable=True)
    __table_args__ = (
        UniqueConstraint("user_id","event_key",name="uq_passenger_notification_event"),
        CheckConstraint("kind IN ('booking','payment','change','journey_complete','expiry_warning','expired')"),
        Index("ix_passenger_notification_inbox","user_id","occurred_at","id"),
        Index("ix_passenger_notification_unread","user_id","read_at","occurred_at"),
    )
