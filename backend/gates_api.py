"""Local virtual gate simulator. No real gates or transit infrastructure."""
from datetime import datetime, timezone
from uuid import uuid4, UUID

import jwt
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from database import get_db
from auth_api import get_current_user
from user_models import User
from models import Station
from ticket_models import Ticket
from gate_models import GateEvent
from gate_rules import GateRejected, validate_scan, validate_selected_ticket
from ticket_security import decode_ticket_payload
from route_service import route_stations

router = APIRouter(prefix="/gates", tags=["Virtual AFC simulator"])

class GateScan(BaseModel):
    model_config = ConfigDict(extra="forbid")
    station_id: int = Field(gt=0)
    qr_payload: str = Field(min_length=20, max_length=3000)
    expected_ticket_id: UUID | None = None

class EventResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    ticket_id: UUID
    station_id: int
    direction: str
    decision: str
    reason: str
    presented_version: int
    created_at: datetime

def process_scan(request, direction, passenger, db):
    # Only accept trusted MetroFlex demo ticket payloads, never external QR codes.
    try:
        ticket_id, version = decode_ticket_payload(request.qr_payload)
    except jwt.ExpiredSignatureError:
        raise HTTPException(410, "TICKET_EXPIRED")
    except jwt.InvalidTokenError:
        raise HTTPException(400, "INVALID_DEMO_QR")

    try:
        validate_selected_ticket(ticket_id, request.expected_ticket_id)
    except GateRejected as error:
        raise HTTPException(error.code, detail=error.reason)

    station = db.get(Station, request.station_id)
    if station is None or not station.is_active:
        raise HTTPException(404, "Active station not found")

    # Lock the ticket row to serialize competing scans and future modifications.
    ticket = db.scalar(select(Ticket).where(
        Ticket.id == ticket_id, Ticket.user_id == passenger.id
    ).with_for_update())
    if ticket is None:
        raise HTTPException(404, "Ticket not found")

    now = datetime.now(timezone.utc)
    def make_event(decision, reason):
        return GateEvent(id=str(uuid4()), ticket_id=ticket.id,
                         station_id=station.id, direction=direction,
                         decision=decision, reason=reason,
                         presented_version=version, created_at=now)

    try:
        path = route_stations(db, ticket.source_id, ticket.destination_id) if direction == "exit" else []
        allowed = [s.id for s in path[1:]] if path else None
        next_status = validate_scan(ticket, direction, station.id, version, now, allowed)
    except GateRejected as error:
        event = make_event("rejected", error.reason)
        db.add(event)
        db.commit()
        raise HTTPException(error.code, detail=error.reason)

    ticket.status = next_status
    if direction == "entry":
        ticket.entered_at = now
    else:
        ticket.exited_at = now

    early_exit = direction == "exit" and station.id != ticket.destination_id
    reason = "ENTRY_ACCEPTED" if direction == "entry" else ("EARLY_EXIT_ACCEPTED_NO_REFUND" if early_exit else "EXIT_ACCEPTED")
    event = make_event("accepted", reason)
    db.add(event)
    db.commit()
    db.refresh(ticket)
    db.refresh(event)

    return {
        "accepted": True, "demo_only": True, "ticket_id": ticket.id,
        "station_id": station.id, "direction": direction, "status": ticket.status,
        "version": ticket.version, "event_id": event.id,
        "reason": reason, "planned_destination_id": ticket.destination_id,
        "actual_exit_station_id": station.id if direction == "exit" else None,
        "early_exit": early_exit, "refund_paise": 0,
        "paid_fare_paise": ticket.paid_fare_paise,
        "entered_at": ticket.entered_at, "exited_at": ticket.exited_at,
    }

@router.post("/entry")
def entry(request: GateScan, passenger: User = Depends(get_current_user),
          db: Session = Depends(get_db)):
    return process_scan(request, "entry", passenger, db)

@router.post("/exit")
def exit_gate(request: GateScan, passenger: User = Depends(get_current_user),
              db: Session = Depends(get_db)):
    return process_scan(request, "exit", passenger, db)

@router.get("/events", response_model=list[EventResponse])
def events(limit: int = Query(default=20, ge=1, le=100),
           offset: int = Query(default=0, ge=0),
           passenger: User = Depends(get_current_user),
           db: Session = Depends(get_db)):
    return db.scalars(select(GateEvent).join(Ticket, Ticket.id == GateEvent.ticket_id)
                      .where(Ticket.user_id == passenger.id)
                      .order_by(GateEvent.created_at.desc(), GateEvent.id)
                      .limit(limit).offset(offset)).all()


@router.get("/allowed-exits/{ticket_id}")
def allowed_exits(ticket_id: UUID, passenger: User = Depends(get_current_user),
                  db: Session = Depends(get_db)):
    ticket = db.scalar(select(Ticket).where(
        Ticket.id == str(ticket_id), Ticket.user_id == passenger.id))
    if ticket is None:
        raise HTTPException(404, "Ticket not found")
    path = route_stations(db, ticket.source_id, ticket.destination_id)
    return {
        "ticket_id": ticket.id,
        "ticket_version": ticket.version,
        "route_available": bool(path),
        "route_policy": "Fewer stops; stable station-code order breaks ties",
        "planned_route": [{"id": s.id, "name": s.name, "code": s.code} for s in path],
        "allowed_exit_station_ids": [s.id for s in path[1:]] if path else [ticket.destination_id],
        "refund_policy": "non_refundable",
        "demo_only": True,
    }
