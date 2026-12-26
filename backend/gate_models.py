"""Gate-event audit trail for the virtual gate simulator."""
from sqlalchemy import Column, DateTime, ForeignKey, Integer, String, CheckConstraint
from database import Base
from models import Station
from ticket_models import Ticket

class GateEvent(Base):
    __tablename__ = "gate_events"

    id = Column(String(36), primary_key=True)
    ticket_id = Column(String(36), ForeignKey("tickets.id"), nullable=False, index=True)
    station_id = Column(Integer, ForeignKey("stations.id"), nullable=False)
    direction = Column(String(10), nullable=False)
    decision = Column(String(10), nullable=False)
    reason = Column(String(80), nullable=False)
    presented_version = Column(Integer, nullable=False)
    created_at = Column(DateTime(timezone=True), nullable=False)
    __table_args__ = (
        CheckConstraint("direction IN ('entry','exit')"),
        CheckConstraint("decision IN ('accepted','rejected')"),
        CheckConstraint("presented_version >= 1"),
    )
