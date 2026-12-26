"""Read-only station and fare quote endpoints for the existing FastAPI app."""
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from database import get_db
from models import Station, Fare
from fare_rules import FareType, fare_for, adjustment

router = APIRouter(tags=["Stations and fares"])

def serialize_station(station):
    return {
        "id": station.id, "code": station.code, "name": station.name,
        "line": station.line, "is_interchange": station.is_interchange,
        "is_active": station.is_active,
    }

def require_station(db, station_id):
    station = db.get(Station, station_id)
    if station is None or not station.is_active:
        raise HTTPException(404, "Active station not found")
    return station

@router.get("/stations")
def list_stations(db: Session = Depends(get_db)):
    stations = db.scalars(select(Station).where(Station.is_active.is_(True)).order_by(Station.code)).all()
    return [serialize_station(s) for s in stations]

@router.get("/stations/{station_id}")
def get_station(station_id: int, db: Session = Depends(get_db)):
    return serialize_station(require_station(db, station_id))

def standard_fare(db, source_id, destination_id):
    if source_id == destination_id:
        raise HTTPException(400, "Source and destination must differ")
    require_station(db, source_id)
    require_station(db, destination_id)
    amount = db.scalar(select(Fare.amount_paise).where(
        Fare.source_id == source_id, Fare.destination_id == destination_id
    ))
    if amount is None:
        raise HTTPException(404, "Fare not available")
    return amount

@router.get("/fares")
def quote(source_id: int, destination_id: int,
          fare_type: FareType = "discounted", db: Session = Depends(get_db)):
    standard = standard_fare(db, source_id, destination_id)
    return {
        "source_id": source_id, "destination_id": destination_id,
        "fare_type": fare_type, "currency": "INR",
        "standard_fare_paise": standard,
        "amount_paise": fare_for(standard, fare_type),
    }

class RecalculateRequest(BaseModel):
    source_id: int = Field(gt=0)
    original_destination_id: int = Field(gt=0)
    new_destination_id: int = Field(gt=0)
    fare_type: FareType = "discounted"

@router.post("/fares/recalculate")
def recalculate(request: RecalculateRequest, db: Session = Depends(get_db)):
    original = fare_for(standard_fare(db, request.source_id, request.original_destination_id), request.fare_type)
    revised = fare_for(standard_fare(db, request.source_id, request.new_destination_id), request.fare_type)
    return {
        "source_id": request.source_id,
        "original_destination_id": request.original_destination_id,
        "new_destination_id": request.new_destination_id,
        "fare_type": request.fare_type,
        "currency": "INR",
        **adjustment(original, revised),
        "quote_only": True,
    }
