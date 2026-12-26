"""Transactional and owner-authenticated destination-change API."""
from datetime import datetime, timezone
from typing import Literal
from uuid import UUID, uuid4

from fastapi import APIRouter, Depends, HTTPException, Query, Response
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from database import get_db
from auth_api import get_current_user
from user_models import User
from ticket_models import Ticket, Payment
from modification_models import TicketModification
from fares_api import standard_fare
from fare_rules import fare_for
from gateway_rules import GatewayError, require_simulated
from modification_rules import (
    ModificationRejected, assert_modifiable, settlement, check_confirmation,
)

router = APIRouter(prefix="/tickets", tags=["Flexible destination changes"])

class ModificationQuoteRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    new_destination_id: int = Field(gt=0)

class ModifyRequest(ModificationQuoteRequest):
    expected_version: int = Field(gt=0)
    expected_new_fare_paise: int = Field(ge=0)
    modification_reference: UUID
    simulated_payment: Literal["success", "failure"] = "success"

class ModificationResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    ticket_id: UUID
    modification_reference: UUID
    previous_destination_id: int
    new_destination_id: int
    previous_fare_paise: int
    new_fare_paise: int
    fare_difference_paise: int
    paid_before_paise: int
    additional_payment_paise: int
    simulated_refund_paise: int
    refund_review_paise: int
    paid_after_paise: int
    previous_version: int
    new_version: int
    journey_status: str
    payment_id: UUID | None
    created_at: datetime
    currency: Literal["INR"] = "INR"
    demo_only: Literal[True] = True

def owned_ticket(db, ticket_id, user_id, lock=False):
    stmt = select(Ticket).where(Ticket.id == str(ticket_id), Ticket.user_id == user_id)
    if lock:
        stmt = stmt.with_for_update()
    ticket = db.scalar(stmt)
    if ticket is None:
        raise HTTPException(404, "Ticket not found")
    return ticket

def calculate(db, ticket, new_destination_id, now):
    try:
        assert_modifiable(ticket, new_destination_id, now)
        amount = fare_for(standard_fare(db, ticket.source_id, new_destination_id), ticket.fare_type)
        return settlement(ticket, amount)
    except ModificationRejected as error:
        raise HTTPException(error.code, detail=error.reason)

@router.post("/{ticket_id}/modification-quote")
def modification_quote(ticket_id: UUID, request: ModificationQuoteRequest,
                       passenger: User = Depends(get_current_user),
                       db: Session = Depends(get_db)):
    ticket = owned_ticket(db, ticket_id, passenger.id)
    quote = calculate(db, ticket, request.new_destination_id, datetime.now(timezone.utc))
    return {
        "ticket_id": ticket.id, "source_id": ticket.source_id,
        "previous_destination_id": ticket.destination_id,
        "new_destination_id": request.new_destination_id,
        "current_version": ticket.version, "journey_status": ticket.status,
        **quote, "refund_requires_eligibility_check": quote["refund_review_paise"] > 0,
        "quote_only": True, "currency": "INR", "demo_only": True,
        "refund_policy": "non_refundable",
    }

@router.post("/{ticket_id}/modify", status_code=201, response_model=ModificationResponse,
             responses={200: {"description": "Existing modification returned (idempotent retry)"}})
def modify(ticket_id: UUID, request: ModifyRequest, response: Response,
           passenger: User = Depends(get_current_user), db: Session = Depends(get_db)):
    # Same lock as virtual entry/exit; changes and gate scans serialize.
    ticket = owned_ticket(db, ticket_id, passenger.id, lock=True)
    existing = db.scalar(select(TicketModification).where(
        TicketModification.ticket_id == ticket.id,
        TicketModification.modification_reference == str(request.modification_reference),
    ))
    if existing is not None:
        if (existing.new_destination_id != request.new_destination_id
            or existing.previous_version != request.expected_version
            or existing.new_fare_paise != request.expected_new_fare_paise
            or request.simulated_payment != "success"):
            raise HTTPException(409, "MODIFICATION_REFERENCE_CONFLICT")
        response.status_code = 200
        return existing

    now = datetime.now(timezone.utc)
    # Avoid quoting against a stale ticket version.
    if ticket.version != request.expected_version:
        raise HTTPException(409, "TICKET_VERSION_CHANGED_REQUOTE")
    quote = calculate(db, ticket, request.new_destination_id, now)
    try:
        check_confirmation(ticket, quote, request.expected_version,
                           request.expected_new_fare_paise, request.simulated_payment)
    except ModificationRejected as error:
        raise HTTPException(error.code, detail=error.reason)

    if quote["additional_payment_paise"] > 0:
        try:
            require_simulated()
        except GatewayError as error:
            raise HTTPException(error.code, error.reason)
    try:
        change = create_modification_records(db, ticket, request.new_destination_id,
            request.modification_reference, quote, "simulated", now)
        db.commit()
        db.refresh(change)
    except Exception:
        db.rollback()
        raise
    return change


def create_modification_records(db, ticket, destination_id, reference, quote, provider, now):
    """Prepare a validated change in the caller's existing ticket transaction."""
    payment = None
    if quote["additional_payment_paise"] > 0:
        payment = Payment(id=str(uuid4()), ticket_id=ticket.id,
            amount_paise=quote["additional_payment_paise"], kind="adjustment",
            status="succeeded", provider=provider, created_at=now)
        db.add(payment)
        db.flush()
    change = TicketModification(
        id=str(uuid4()), ticket_id=ticket.id, modification_reference=str(reference),
        previous_destination_id=ticket.destination_id, new_destination_id=destination_id,
        previous_version=ticket.version, new_version=ticket.version + 1,
        journey_status=ticket.status, payment_id=payment.id if payment else None,
        created_at=now, **quote,
    )
    ticket.destination_id = destination_id
    ticket.current_fare_paise = quote["new_fare_paise"]
    ticket.paid_fare_paise = quote["paid_after_paise"]
    ticket.version += 1
    db.add(change)
    db.flush()
    return change

@router.get("/{ticket_id}/modifications", response_model=list[ModificationResponse])
def modification_history(ticket_id: UUID,
                         limit: int = Query(default=20, ge=1, le=100),
                         offset: int = Query(default=0, ge=0),
                         passenger: User = Depends(get_current_user),
                         db: Session = Depends(get_db)):
    ticket = owned_ticket(db, ticket_id, passenger.id)
    return db.scalars(select(TicketModification)
                      .where(TicketModification.ticket_id == ticket.id)
                      .order_by(TicketModification.new_version.desc())
                      .limit(limit).offset(offset)).all()
