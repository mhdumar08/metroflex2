"""Persistent test-mode provider orders, separate from immutable fare ledger."""
from sqlalchemy import Column, DateTime, ForeignKey, Integer, String, UniqueConstraint, CheckConstraint
from database import Base
from models import Station
from user_models import User
from ticket_models import Ticket, Payment
from modification_models import TicketModification

class GatewayOrder(Base):
    __tablename__ = "gateway_orders"
    id = Column(String(36), primary_key=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    purpose = Column(String(20), nullable=False)
    reference = Column(String(36), nullable=False)
    open_key = Column(String(64), unique=True, nullable=True)
    target_ticket_id = Column(String(36), ForeignKey("tickets.id"), nullable=True)
    source_id = Column(Integer, ForeignKey("stations.id"), nullable=False)
    destination_id = Column(Integer, ForeignKey("stations.id"), nullable=False)
    fare_type = Column(String(20), nullable=False)
    expected_version = Column(Integer, nullable=True)
    expected_fare_paise = Column(Integer, nullable=False)
    amount_paise = Column(Integer, nullable=False)
    provider_order_id = Column(String(80), unique=True, nullable=True)
    provider_payment_id = Column(String(80), unique=True, nullable=True)
    status = Column(String(20), nullable=False)
    reason = Column(String(100), nullable=True)
    result_ticket_id = Column(String(36), ForeignKey("tickets.id"), nullable=True)
    result_change_id = Column(String(36), ForeignKey("ticket_modifications.id"), nullable=True)
    created_at = Column(DateTime(timezone=True), nullable=False)
    updated_at = Column(DateTime(timezone=True), nullable=False)
    __table_args__ = (
        UniqueConstraint("user_id", "purpose", "reference", name="uq_gateway_reference"),
        CheckConstraint("purpose IN ('booking','modification')"),
        CheckConstraint("status IN ('creating','ready','applied','review','stale')"),
        CheckConstraint("amount_paise >= 100 AND expected_fare_paise >= amount_paise"),
        CheckConstraint("fare_type IN ('discounted','standard')"),
        CheckConstraint("source_id != destination_id"),
        CheckConstraint("(purpose = 'booking' AND target_ticket_id IS NULL AND expected_version IS NULL) OR (purpose = 'modification' AND target_ticket_id IS NOT NULL AND expected_version >= 1)"),
        CheckConstraint("status != 'applied' OR (provider_payment_id IS NOT NULL AND result_ticket_id IS NOT NULL)"),
    )
