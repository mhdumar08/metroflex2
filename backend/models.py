
from sqlalchemy import (
    Column, Integer, String, Boolean,
    ForeignKey, UniqueConstraint, CheckConstraint
)
from database import Base


class Station(Base):
    __tablename__ = "stations"

    id = Column(Integer, primary_key=True)
    code = Column(String(20), unique=True, nullable=False)
    name = Column(String(100), nullable=False)
    line = Column(String(50), nullable=False)
    is_interchange = Column(Boolean, default=False)
    is_active = Column(Boolean, default=True)


class Fare(Base):
    __tablename__ = "fares"

    id = Column(Integer, primary_key=True)

    source_id = Column(
        Integer, ForeignKey("stations.id"), nullable=False
    )

    destination_id = Column(
        Integer, ForeignKey("stations.id"), nullable=False
    )

    amount_paise = Column(Integer, nullable=False)

    __table_args__ = (
        UniqueConstraint("source_id", "destination_id"),
        CheckConstraint("amount_paise >= 0"),
        CheckConstraint("source_id != destination_id"),
    )
