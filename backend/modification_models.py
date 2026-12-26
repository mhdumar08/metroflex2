"""Immutable audit record of each successful destination modification."""
from sqlalchemy import Column, DateTime, ForeignKey, Integer, String, UniqueConstraint, CheckConstraint
from database import Base
from models import Station
from ticket_models import Ticket, Payment

class TicketModification(Base):
    __tablename__ = "ticket_modifications"
    id = Column(String(36), primary_key=True)
    ticket_id = Column(String(36), ForeignKey("tickets.id"), nullable=False, index=True)
    modification_reference = Column(String(36), nullable=False)
    previous_destination_id = Column(Integer, ForeignKey("stations.id"), nullable=False)
    new_destination_id = Column(Integer, ForeignKey("stations.id"), nullable=False)
    previous_fare_paise = Column(Integer, nullable=False)
    new_fare_paise = Column(Integer, nullable=False)
    fare_difference_paise = Column(Integer, nullable=False)
    paid_before_paise = Column(Integer, nullable=False)
    additional_payment_paise = Column(Integer, nullable=False)
    simulated_refund_paise = Column(Integer, nullable=False)
    refund_review_paise = Column(Integer, nullable=False)
    paid_after_paise = Column(Integer, nullable=False)
    previous_version = Column(Integer, nullable=False)
    new_version = Column(Integer, nullable=False)
    journey_status = Column(String(20), nullable=False)
    payment_id = Column(String(36), ForeignKey("payments.id"), nullable=True)
    created_at = Column(DateTime(timezone=True), nullable=False)
    __table_args__ = (
        UniqueConstraint("ticket_id", "modification_reference", name="uq_modification_reference"),
        UniqueConstraint("ticket_id", "new_version", name="uq_ticket_new_version"),
        CheckConstraint("new_version = previous_version + 1 AND previous_version >= 1"),
        CheckConstraint("previous_destination_id != new_destination_id"),
        CheckConstraint("journey_status IN ('issued','entered')"),
        CheckConstraint("previous_fare_paise >= 0 AND new_fare_paise >= 0"),
        CheckConstraint("fare_difference_paise = new_fare_paise - previous_fare_paise"),
        CheckConstraint("paid_before_paise >= 0 AND paid_after_paise >= new_fare_paise"),
        CheckConstraint("additional_payment_paise >= 0 AND simulated_refund_paise >= 0 AND refund_review_paise >= 0"),
        CheckConstraint("paid_after_paise = paid_before_paise + additional_payment_paise - simulated_refund_paise"),
        CheckConstraint("NOT (additional_payment_paise > 0 AND simulated_refund_paise > 0)"),
    )
