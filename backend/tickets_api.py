"""Authenticated booking and digital ticket retrieval (simulation only)."""
from datetime import datetime, timezone
from typing import Literal
from uuid import UUID, uuid4

from fastapi import APIRouter, Depends, HTTPException, Query, Response
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from database import get_db
from auth_api import get_current_user
from user_models import User
from ticket_models import Ticket, Payment
from fares_api import standard_fare
from fare_rules import FareType, fare_for
from gateway_rules import GatewayError, require_simulated
from ticket_security import ticket_secret, expiry_from, make_ticket_payload, render_demo_qr

ticket_secret()
router = APIRouter(prefix="/tickets", tags=["Demo ticket booking"])

class BookingRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    source_id: int = Field(gt=0)
    destination_id: int = Field(gt=0)
    fare_type: FareType = "discounted"
    booking_reference: UUID
    simulated_payment: Literal["success", "failure"] = "success"

class TicketResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    user_id: int
    booking_reference: UUID
    source_id: int
    original_destination_id: int
    destination_id: int
    fare_type: FareType
    original_fare_paise: int
    current_fare_paise: int
    paid_fare_paise: int
    status: str
    version: int
    issued_at: datetime
    expires_at: datetime
    entered_at: datetime | None
    exited_at: datetime | None
    currency: Literal["INR"] = "INR"
    demo_only: Literal[True] = True
    payment_provider: Literal["simulated", "razorpay_test"] = "simulated"

def find_booking(db, user_id, reference):
    return db.scalar(select(Ticket).where(
        Ticket.user_id == user_id,
        Ticket.booking_reference == str(reference),
    ))

def check_repeated_booking(ticket, request):
    if (ticket.source_id != request.source_id
        or ticket.original_destination_id != request.destination_id
        or ticket.fare_type != request.fare_type
        or request.simulated_payment != "success"):
        raise HTTPException(409, "Booking reference already used for a different request")
    return ticket

def create_booking_records(db, user_id, reference, source_id, destination_id, fare_type, amount, provider, now):
    """Prepare booking and fare ledger in caller's transaction, without committing."""
    ticket = Ticket(id=str(uuid4()), user_id=user_id,
        booking_reference=str(reference), source_id=source_id,
        original_destination_id=destination_id, destination_id=destination_id,
        fare_type=fare_type, original_fare_paise=amount, current_fare_paise=amount,
        paid_fare_paise=amount, status="issued", version=1, issued_at=now,
        expires_at=expiry_from(now), payment_provider=provider)
    payment = Payment(id=str(uuid4()), ticket_id=ticket.id, amount_paise=amount,
        kind="booking", status="succeeded", provider=provider, created_at=now)
    db.add(ticket)
    db.flush()
    db.add(payment)
    db.flush()
    return ticket, payment

@router.post("/book", status_code=201, response_model=TicketResponse,
             responses={200: {"description": "Existing booking returned (idempotent retry)"}})
def book(request: BookingRequest, response: Response,
         passenger: User = Depends(get_current_user),
         db: Session = Depends(get_db)):
    user_id = passenger.id
    existing = find_booking(db, user_id, request.booking_reference)
    if existing:
        response.status_code = 200
        return check_repeated_booking(existing, request)

    amount = fare_for(standard_fare(db, request.source_id, request.destination_id),
                      request.fare_type)
    if request.simulated_payment == "failure":
        raise HTTPException(402, "Simulated payment failed; no ticket or charge created")

    try:
        require_simulated()
    except GatewayError as error:
        raise HTTPException(error.code, error.reason)
    now = datetime.now(timezone.utc)
    try:
        ticket, _payment = create_booking_records(db, user_id, request.booking_reference,
            request.source_id, request.destination_id, request.fare_type, amount, "simulated", now)
        db.commit()
        db.refresh(ticket)
    except IntegrityError:
        db.rollback()
        existing = find_booking(db, user_id, request.booking_reference)
        if existing:
            response.status_code = 200
            return check_repeated_booking(existing, request)
        raise
    return ticket

@router.get("", response_model=list[TicketResponse])
def list_tickets(limit: int = Query(default=20, ge=1, le=100),
                 offset: int = Query(default=0, ge=0),
                 passenger: User = Depends(get_current_user),
                 db: Session = Depends(get_db)):
    return db.scalars(select(Ticket).where(Ticket.user_id == passenger.id)
                      .order_by(Ticket.issued_at.desc(), Ticket.id)
                      .limit(limit).offset(offset)).all()

def require_owned_ticket(db, ticket_id, passenger_id):
    ticket = db.scalar(select(Ticket).where(
        Ticket.id == str(ticket_id), Ticket.user_id == passenger_id))
    if ticket is None:
        raise HTTPException(404, "Ticket not found")
    return ticket

@router.get("/{ticket_id}", response_model=TicketResponse)
def get_ticket(ticket_id: UUID, passenger: User = Depends(get_current_user),
               db: Session = Depends(get_db)):
    return require_owned_ticket(db, ticket_id, passenger.id)

def active_payload(ticket):
    if ticket.status not in ("issued", "entered"):
        raise HTTPException(409, "Ticket is not active")
    if datetime.now(timezone.utc) >= ticket.expires_at:
        raise HTTPException(410, "Ticket has expired")
    return make_ticket_payload(ticket.id, ticket.version, ticket.issued_at, ticket.expires_at)

@router.get("/{ticket_id}/qr-payload")
def qr_payload(ticket_id: UUID, response: Response,
               passenger: User = Depends(get_current_user),
               db: Session = Depends(get_db)):
    ticket = require_owned_ticket(db, ticket_id, passenger.id)
    response.headers["Cache-Control"] = "no-store"
    return {"payload": active_payload(ticket), "demo_only": True}

@router.get("/{ticket_id}/qr", response_class=Response,
            responses={200: {"content": {"image/svg+xml": {}}}})
def qr_image(ticket_id: UUID, passenger: User = Depends(get_current_user),
             db: Session = Depends(get_db)):
    ticket = require_owned_ticket(db, ticket_id, passenger.id)
    return Response(content=render_demo_qr(active_payload(ticket)),
                    media_type="image/svg+xml", headers={"Cache-Control": "no-store"})
