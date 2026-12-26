"""Lazy idempotent projection of committed passenger events into a durable inbox."""
from datetime import datetime,timedelta,timezone
from uuid import uuid4
from sqlalchemy import and_,or_,case,exists,func,literal,select
from sqlalchemy.dialects.postgresql import insert
from models import Station
from ticket_models import Ticket,Payment
from modification_models import TicketModification
from gate_models import GateEvent
from gate_rules import JOURNEY_LIMIT_MINUTES
from notification_models import PassengerNotification as N
from notification_rules import LOOKBACK_DAYS,WARNING_MINUTES,inr,provider_label,expiry_notice

BATCH=150

def recent(now):
    return now-timedelta(days=LOOKBACK_DAYS)

def missing(user_id,expression):
    return ~exists(select(N.id).where(N.user_id==user_id,N.event_key==expression))

def count_unread(db,user_id,now):
    return int(db.scalar(select(func.count(N.id)).where(
        N.user_id==user_id,N.occurred_at>=recent(now),N.occurred_at<=now,N.read_at.is_(None))) or 0)

def sync_notifications(db,user_id,now=None):
    now=now or datetime.now(timezone.utc);start=recent(now)
    stations=dict(db.execute(select(Station.id,Station.name)).all())
    def name(s):return stations.get(s,f"Station {s}")
    candidates=[];more=False
    def batch(rows):
        nonlocal more
        rows=list(rows);more=more or len(rows)>BATCH
        return rows[:BATCH]
    def event(key,kind,title,message,ticket_id,stamp,payment_id=None):
        candidates.append({"event_key":key,"kind":kind,"title":title,"message":message,
                           "ticket_id":ticket_id,"payment_id":payment_id,"occurred_at":stamp})
    # A succeeded fare ledger row is authoritative; pending/failed payments and
    # provider orders merely created or under review cannot generate receipts.
    rows=db.execute(select(Payment,Ticket).join(Ticket,Payment.ticket_id==Ticket.id)
        .where(Ticket.user_id==user_id,Payment.status=="succeeded",Payment.kind.in_(("booking","adjustment")),
               Payment.created_at>=start,Payment.created_at<=now,
               missing(user_id,literal("payment:")+Payment.id))
        .order_by(Payment.created_at,Payment.id).limit(BATCH+1))
    for payment,ticket in batch(rows):
        if payment.kind=="booking":
            title="Ticket booking confirmed";kind="booking"
            message=f"{name(ticket.source_id)} to {name(ticket.original_destination_id)}. {inr(payment.amount_paise)} recorded via {provider_label(payment.provider)}. Demo only."
        else:
            title="Additional fare recorded";kind="payment"
            message=f"{inr(payment.amount_paise)} additional fare recorded via {provider_label(payment.provider)}. Demo receipt available."
        event("payment:"+payment.id,kind,title,message,ticket.id,payment.created_at,payment.id)
    changes=db.scalars(select(TicketModification).join(Ticket,TicketModification.ticket_id==Ticket.id)
        .where(Ticket.user_id==user_id,TicketModification.created_at>=start,TicketModification.created_at<=now,
               missing(user_id,literal("change:")+TicketModification.id))
        .order_by(TicketModification.created_at,TicketModification.id).limit(BATCH+1))
    for change in batch(changes):
        amount=change.additional_payment_paise
        detail=(f"Additional fare recorded: {inr(amount)}." if amount>0 else "No additional fare recorded.")
        if change.simulated_refund_paise>0:
            detail+=" Historical simulated refund recorded before the current no-refund policy."
        event("change:"+change.id,"change","Destination changed",
              f"{name(change.previous_destination_id)} to {name(change.new_destination_id)}. Ticket version {change.new_version}. {detail}",
              change.ticket_id,change.created_at)
    exits=db.scalars(select(GateEvent).join(Ticket,GateEvent.ticket_id==Ticket.id)
        .where(Ticket.user_id==user_id,GateEvent.direction=="exit",GateEvent.decision=="accepted",
               GateEvent.created_at>=start,GateEvent.created_at<=now,
               missing(user_id,literal("exit:")+GateEvent.id))
        .order_by(GateEvent.created_at,GateEvent.id).limit(BATCH+1))
    for gate in batch(exits):
        early=gate.reason=="EARLY_EXIT_ACCEPTED_NO_REFUND"
        event("exit:"+gate.id,"journey_complete","Early exit accepted" if early else "Journey completed",
              f"Virtual exit accepted at {name(gate.station_id)}. "+("Early exit is non-refundable." if early else "Your demonstration journey is complete."),
              gate.ticket_id,gate.created_at)
    # The SQL selection and Python deadline rule use the same effective deadline.
    # Filter existing keys before limiting so an already-projected batch cannot
    # starve new events. Actual expiry and warning are separate immutable events.
    journey=Ticket.entered_at+timedelta(minutes=JOURNEY_LIMIT_MINUTES)
    earlier=and_(Ticket.entered_at.is_not(None),journey<Ticket.expires_at)
    deadline=case((earlier,journey),else_=Ticket.expires_at)
    stage=case((earlier,"journey"),else_="ticket")
    ended=or_(and_(earlier,journey<now),and_(~earlier,Ticket.expires_at<=now))
    kind=case((ended,"expired"),else_="expiry_warning")
    key=kind+literal(":")+stage+literal(":")+Ticket.id
    due=db.scalars(select(Ticket).where(Ticket.user_id==user_id,
        Ticket.exited_at.is_(None),or_(
          and_(Ticket.status=="issued",Ticket.entered_at.is_(None)),
          and_(Ticket.status=="entered",Ticket.entered_at.is_not(None),Ticket.entered_at<=now),
          and_(Ticket.status=="expired",ended)),
        deadline>=start,deadline<=now+timedelta(minutes=WARNING_MINUTES),missing(user_id,key))
        .order_by(deadline,Ticket.id).limit(BATCH+1))
    for ticket in batch(due):
        notice=expiry_notice(ticket,now)
        if notice:candidates.append(notice)
    inserted=0
    if candidates:
        # The unique key prevents duplicates on repeated refresh, two devices or
        # concurrent synchronizations. These inserts do not touch source rows.
        rows=[{"id":str(uuid4()),"user_id":user_id,**item} for item in candidates]
        stmt=insert(N).values(rows).on_conflict_do_nothing(constraint="uq_passenger_notification_event").returning(N.id)
        inserted=len(db.execute(stmt).all())
    db.commit()
    return {"inserted":inserted,"unread_count":count_unread(db,user_id,now),
            "more_to_sync":more,"lookback_days":LOOKBACK_DAYS,"demo_only":True}
