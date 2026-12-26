"""Owner-authenticated test-mode checkout, verification, and reconciliation."""
from datetime import datetime, timezone
from uuid import UUID, uuid4

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from database import get_db
from security_service import note_payment_review
from auth_api import get_current_user
from user_models import User
from gateway_models import GatewayOrder
from modification_models import TicketModification
from fare_rules import FareType, fare_for
from fares_api import standard_fare
from tickets_api import find_booking, create_booking_records
from modifications_api import owned_ticket, calculate, create_modification_records
from gateway_rules import (
    GatewayError, payment_mode, test_credentials, order_fields_valid,
    signature_ok, captured_payment_valid, dedupe_key, identifier,
)
import gateway_client

router = APIRouter(prefix="/payments", tags=["Razorpay test-mode payments"])

def now():
    return datetime.now(timezone.utc)

def provider_call(function, *args):
    try:
        return function(*args)
    except GatewayError as error:
        raise HTTPException(error.code, error.reason) from None

def credentials():
    return provider_call(test_credentials)

class StrictRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

class BookingOrderRequest(StrictRequest):
    source_id: int = Field(gt=0)
    destination_id: int = Field(gt=0)
    fare_type: FareType = "discounted"
    booking_reference: UUID
    expected_fare_paise: int = Field(ge=100)

class ModificationOrderRequest(StrictRequest):
    new_destination_id: int = Field(gt=0)
    expected_version: int = Field(gt=0)
    expected_new_fare_paise: int = Field(ge=100)
    modification_reference: UUID

class VerifyRequest(StrictRequest):
    razorpay_order_id: str = Field(min_length=7, max_length=80)
    razorpay_payment_id: str = Field(min_length=5, max_length=80)
    razorpay_signature: str = Field(min_length=64, max_length=64)

def public_config():
    try:
        mode = payment_mode()
    except GatewayError:
        return {"mode": "invalid", "configured": False, "test_only": True}
    configured = mode == "simulated"
    if mode == "razorpay_test":
        try:
            test_credentials()
            configured = True
        except GatewayError:
            configured = False
    return {"mode": mode, "configured": configured, "test_only": True}

@router.get("/config")
def config(passenger: User = Depends(get_current_user)):
    return public_config()

def view(order, checkout_allowed=None, reason=None):
    cfg = public_config()
    enabled = cfg["mode"] == "razorpay_test" and cfg["configured"]
    checkout = enabled and order.status == "ready" and bool(order.provider_order_id)
    if checkout_allowed is not None:
        checkout = checkout and checkout_allowed
    return {
        "id": order.id, "purpose": order.purpose, "reference": order.reference,
        "source_id": order.source_id, "destination_id": order.destination_id,
        "fare_type": order.fare_type, "expected_version": order.expected_version,
        "target_ticket_id": order.target_ticket_id, "expected_fare_paise": order.expected_fare_paise,
        "amount_paise": order.amount_paise, "currency": "INR", "provider": "razorpay_test",
        "provider_order_id": order.provider_order_id, "provider_payment_id": order.provider_payment_id,
        "status": order.status, "reason": reason or order.reason,
        "result_ticket_id": order.result_ticket_id, "result_change_id": order.result_change_id,
        "checkout_allowed": checkout, "key_id": test_credentials()[0] if checkout else None,
        "created_at": order.created_at, "updated_at": order.updated_at,
        "demo_only": True, "refund_policy": "non_refundable",
    }

def reference_order(db, user_id, purpose, reference):
    return db.scalar(select(GatewayOrder).where(
        GatewayOrder.user_id == user_id, GatewayOrder.purpose == purpose,
        GatewayOrder.reference == str(reference)))

def require_order(db, order_id, user_id, lock=False):
    stmt = select(GatewayOrder).where(GatewayOrder.id == str(order_id),
                                     GatewayOrder.user_id == user_id)
    if lock:
        stmt = stmt.with_for_update()
    order = db.scalar(stmt)
    if not order:
        raise HTTPException(404, "Payment order not found")
    return order

def match_order(order, values):
    fields = ("purpose","source_id","destination_id","fare_type","target_ticket_id",
              "expected_version","expected_fare_paise","amount_paise")
    return all(getattr(order, field) == values[field] for field in fields)

def reference_result(order, values):
    if not match_order(order, values):
        raise HTTPException(409, "PAYMENT_REFERENCE_CONFLICT")
    return view(order)

def open_result(order, values):
    if not match_order(order, values):
        raise HTTPException(409, "ANOTHER_CHECKOUT_PENDING_FOR_THIS_TICKET_USE_PAYMENTS_PAGE")
    return view(order)

def make_order(db, user_id, reference, open_key, **values):
    existing = reference_order(db, user_id, values["purpose"], reference)
    if existing:
        return reference_result(existing, values)
    existing = db.scalar(select(GatewayOrder).where(GatewayOrder.open_key == open_key))
    if existing:
        if existing.user_id != user_id:
            raise HTTPException(409, "PAYMENT_ORDER_CONFLICT")
        return open_result(existing, values)
    order = GatewayOrder(id=str(uuid4()), user_id=user_id, reference=str(reference),
                         open_key=open_key, status="creating", created_at=now(),
                         updated_at=now(), **values)
    try:
        db.add(order)
        db.flush()  # reserve unique reference and pending key before external API call
    except IntegrityError:
        db.rollback()
        existing = reference_order(db, user_id, values["purpose"], reference)
        if existing:
            return reference_result(existing, values)
        existing = db.scalar(select(GatewayOrder).where(GatewayOrder.open_key == open_key,
                                                       GatewayOrder.user_id == user_id))
        if existing:
            return open_result(existing, values)
        raise HTTPException(409, "PAYMENT_ORDER_CONFLICT_RETRY")
    try:
        remote = provider_call(gateway_client.create_order, order.id, order.amount_paise)
        if not order_fields_valid(remote, order.id, order.amount_paise):
            raise HTTPException(502, "INVALID_RAZORPAY_ORDER_RESPONSE")
        order.provider_order_id = remote["id"]
        order.status = "ready"
        order.updated_at = now()
        db.commit()
        db.refresh(order)
    except Exception:
        # No provider order ID is exposed to Checkout until local commit.
        # A provider-side order from an ambiguous response is unpaid/orphaned.
        db.rollback()
        raise
    return view(order)

@router.post("/booking-orders")
def create_booking_order(request: BookingOrderRequest, passenger: User = Depends(get_current_user),
                         db: Session = Depends(get_db)):
    credentials()
    user_id = passenger.id
    values = dict(purpose="booking", target_ticket_id=None, source_id=request.source_id,
                  destination_id=request.destination_id, fare_type=request.fare_type,
                  expected_version=None, expected_fare_paise=request.expected_fare_paise,
                  amount_paise=request.expected_fare_paise)
    existing = reference_order(db, user_id, "booking", request.booking_reference)
    if existing:
        return reference_result(existing, values)
    if find_booking(db, user_id, request.booking_reference):
        raise HTTPException(409, "BOOKING_REFERENCE_ALREADY_USED")
    amount = fare_for(standard_fare(db, request.source_id, request.destination_id), request.fare_type)
    if amount != request.expected_fare_paise:
        raise HTTPException(409, "FARE_CHANGED_REQUOTE")
    return make_order(db, user_id, request.booking_reference, dedupe_key(user_id,"booking",
                      request.source_id,request.destination_id,request.fare_type), **values)

@router.post("/modification-orders/{ticket_id}")
def create_modification_order(ticket_id: UUID, request: ModificationOrderRequest,
                              passenger: User = Depends(get_current_user), db: Session = Depends(get_db)):
    credentials()
    user_id = passenger.id
    existing = reference_order(db, user_id, "modification", request.modification_reference)
    if existing:
        # Return idempotent result even after version has advanced.
        if (existing.target_ticket_id != str(ticket_id)
            or existing.destination_id != request.new_destination_id
            or existing.expected_version != request.expected_version
            or existing.expected_fare_paise != request.expected_new_fare_paise):
            raise HTTPException(409, "PAYMENT_REFERENCE_CONFLICT")
        return view(existing)
    ticket = owned_ticket(db, ticket_id, user_id, lock=True)
    if db.scalar(select(TicketModification.id).where(TicketModification.ticket_id == ticket.id,
            TicketModification.modification_reference == str(request.modification_reference))):
        raise HTTPException(409, "MODIFICATION_REFERENCE_ALREADY_USED")
    if ticket.version != request.expected_version:
        raise HTTPException(409, "TICKET_VERSION_CHANGED_REQUOTE")
    quote = calculate(db, ticket, request.new_destination_id, now())
    if quote["new_fare_paise"] != request.expected_new_fare_paise:
        raise HTTPException(409, "FARE_CHANGED_REQUOTE")
    if quote["additional_payment_paise"] <= 0:
        raise HTTPException(409, "NO_ADDITIONAL_PAYMENT_REQUIRED_USE_MODIFY")
    values = dict(purpose="modification", target_ticket_id=ticket.id, source_id=ticket.source_id,
                  destination_id=request.new_destination_id, fare_type=ticket.fare_type,
                  expected_version=ticket.version, expected_fare_paise=quote["new_fare_paise"],
                  amount_paise=quote["additional_payment_paise"])
    return make_order(db, user_id, request.modification_reference,
                       dedupe_key(user_id,"modification",ticket.id,ticket.version), **values)

@router.get("/orders")
def orders(limit: int = Query(default=50, ge=1, le=100),
           offset: int = Query(default=0, ge=0),
           passenger: User = Depends(get_current_user), db: Session = Depends(get_db)):
    rows = db.scalars(select(GatewayOrder).where(GatewayOrder.user_id == passenger.id)
                      .order_by(GatewayOrder.created_at.desc(),GatewayOrder.id).offset(offset).limit(limit)).all()
    return [view(row) for row in rows]

@router.get("/orders/{order_id}")
def get_order(order_id: UUID, passenger: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return view(require_order(db, order_id, passenger.id))

def intent(db, order):
    """Re-check all fare/version/journey conditions at the time of application."""
    if order.purpose == "booking":
        if find_booking(db, order.user_id, order.reference):
            raise HTTPException(409, "BOOKING_REFERENCE_ALREADY_USED")
        amount = fare_for(standard_fare(db, order.source_id, order.destination_id), order.fare_type)
        if amount != order.amount_paise or amount != order.expected_fare_paise:
            raise HTTPException(409, "FARE_CHANGED_REQUOTE")
        return None, None
    ticket = owned_ticket(db, order.target_ticket_id, order.user_id, lock=True)
    if db.scalar(select(TicketModification.id).where(TicketModification.ticket_id == ticket.id,
            TicketModification.modification_reference == order.reference)):
        raise HTTPException(409, "MODIFICATION_REFERENCE_ALREADY_USED")
    if (ticket.version != order.expected_version or ticket.source_id != order.source_id
        or ticket.fare_type != order.fare_type):
        raise HTTPException(409, "TICKET_VERSION_CHANGED_REQUOTE")
    quote = calculate(db, ticket, order.destination_id, now())
    if (quote["new_fare_paise"] != order.expected_fare_paise
        or quote["additional_payment_paise"] != order.amount_paise):
        raise HTTPException(409, "FARE_CHANGED_REQUOTE")
    return ticket, quote

def close_order(db, order, status, reason=None, payment_id=None):
    previous_status=order.status
    if payment_id:
        # Check before marking applied so autoflush cannot violate the
        # database invariant requiring an associated provider payment ID.
        existing = db.scalar(select(GatewayOrder.id).where(GatewayOrder.provider_payment_id == payment_id,
                                                           GatewayOrder.id != order.id))
        if existing:
            raise HTTPException(409, "PROVIDER_PAYMENT_ALREADY_LINKED")
        order.provider_payment_id = payment_id
    order.status = status
    order.reason = reason
    order.open_key = None
    order.updated_at = now()
    db.commit()
    db.refresh(order)
    if status=="review" and previous_status!="review": note_payment_review()
    return view(order, checkout_allowed=False)


def apply_capture(db, order, payment):
    payment_id = payment.get("id")
    if order.status == "applied":
        if order.provider_payment_id != payment_id:
            raise HTTPException(409,"PROVIDER_PAYMENT_MISMATCH")
        return view(order, checkout_allowed=False)
    if order.status == "review":
        return view(order, checkout_allowed=False)
    # Never link a different provider order/payment to this purchase.
    if payment.get("order_id") != order.provider_order_id or not identifier(payment_id,"pay"):
        raise HTTPException(409,"PROVIDER_PAYMENT_MISMATCH")
    if not captured_payment_valid(payment, order.provider_order_id, order.amount_paise):
        return close_order(db,order,"review","CAPTURE_DETAILS_MISMATCH",payment_id)
    if order.status == "stale":
        return close_order(db,order,"review","CAPTURE_AFTER_ORDER_BECAME_STALE",payment_id)
    existing = db.scalar(select(GatewayOrder.id).where(GatewayOrder.provider_payment_id == payment_id,
                                                       GatewayOrder.id != order.id))
    if existing:
        raise HTTPException(409,"PROVIDER_PAYMENT_ALREADY_LINKED")
    try:
        ticket,quote = intent(db,order)
    except HTTPException as error:
        return close_order(db,order,"review","CAPTURED_BUT_" + str(error.detail).upper().replace(" ","_")[:80],payment_id)
    # Ticket/change, fare ledger and consumed gateway order commit together.
    # If commit fails, recovery polls the provider and retries the transaction.
    if order.purpose == "booking":
        ticket,_payment = create_booking_records(db,order.user_id,order.reference,order.source_id,
                         order.destination_id,order.fare_type,order.amount_paise,"razorpay_test",now())
        order.result_ticket_id = ticket.id
    else:
        change = create_modification_records(db,ticket,order.destination_id,order.reference,quote,"razorpay_test",now())
        order.result_ticket_id = ticket.id
        order.result_change_id = change.id
    return close_order(db,order,"applied",payment_id=payment_id)

@router.post("/orders/{order_id}/confirm")
def confirm(order_id: UUID, request: VerifyRequest, passenger: User = Depends(get_current_user),
            db: Session = Depends(get_db)):
    _key, secret = credentials()
    order = require_order(db,order_id,passenger.id,lock=True)
    if (request.razorpay_order_id != order.provider_order_id
        or not signature_ok(order.provider_order_id,request.razorpay_payment_id,request.razorpay_signature,secret)):
        raise HTTPException(400,"INVALID_PAYMENT_SIGNATURE_OR_ORDER")
    if order.status == "applied":
        if request.razorpay_payment_id != order.provider_payment_id:
            raise HTTPException(409,"PROVIDER_PAYMENT_MISMATCH")
        return view(order, checkout_allowed=False)
    if order.status == "review":
        return view(order, checkout_allowed=False)
    payment = provider_call(gateway_client.fetch_payment,request.razorpay_payment_id)
    if (payment.get("id") != request.razorpay_payment_id or payment.get("order_id") != order.provider_order_id):
        raise HTTPException(409,"PROVIDER_PAYMENT_MISMATCH")
    if payment.get("status") == "captured" or payment.get("captured") is True:
        return apply_capture(db,order,payment)
    if payment.get("status") == "refunded":
        return close_order(db,order,"review","PROVIDER_REPORTED_REFUND",payment["id"])
    return view(order,checkout_allowed=False,reason="PAYMENT_NOT_CAPTURED_CHECK_STATUS")

def reconcile_order(db,order):
    if order.status in ("applied","review"):
        return view(order,checkout_allowed=False)
    items = provider_call(gateway_client.fetch_order_payments,order.provider_order_id)
    if any(item.get("order_id") != order.provider_order_id or not identifier(item.get("id"),"pay") for item in items):
        raise HTTPException(502,"INVALID_PROVIDER_PAYMENT_LIST")
    captured = [p for p in items if p.get("status") == "captured" or p.get("captured") is True]
    if len(captured) > 1:
        return close_order(db,order,"review","MULTIPLE_CAPTURED_PAYMENTS_REVIEW_REQUIRED")
    if captured:
        return apply_capture(db,order,captured[0])
    refunded = [p for p in items if p.get("status") == "refunded"]
    if refunded:
        return close_order(db,order,"review","PROVIDER_REPORTED_REFUND",refunded[0]["id"])
    if any(p.get("status") != "failed" for p in items):
        return view(order,checkout_allowed=False,reason="PAYMENT_PENDING_CAPTURE_CHECK_STATUS")
    if order.status == "stale":
        return view(order,checkout_allowed=False)
    try:
        intent(db,order)
    except HTTPException as error:
        return close_order(db,order,"stale",str(error.detail).upper().replace(" ","_")[:100])
    # No pending, captured or authorized payment and the intent is still valid.
    return view(order,checkout_allowed=True)

@router.post("/orders/{order_id}/reconcile")
def reconcile(order_id: UUID, passenger: User = Depends(get_current_user), db: Session = Depends(get_db)):
    credentials()
    order = require_order(db,order_id,passenger.id,lock=True)
    return reconcile_order(db,order)

@router.post("/orders/{order_id}/abandon")
def abandon(order_id: UUID, passenger: User = Depends(get_current_user), db: Session = Depends(get_db)):
    credentials()
    order = require_order(db,order_id,passenger.id,lock=True)
    result = reconcile_order(db,order)
    if result["status"] != "ready":
        return result
    if not result["checkout_allowed"]:
        raise HTTPException(409,"PAYMENT_PENDING_CAPTURE_CANNOT_ABANDON")
    # This closes MetroFlex's intent, not the provider order. Late captures
    # found through reconciliation go to review and never alter the ticket.
    return close_order(db,order,"stale","ABANDONED_BEFORE_PAYMENT")
