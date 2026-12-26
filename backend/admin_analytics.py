"""Read-only, bounded, database-aggregated metrics over real MetroFlex records."""
from typing import Literal
from datetime import datetime,timedelta,timezone

from sqlalchemy import Date, cast, func, select, case, and_
from models import Station
from ticket_models import Ticket,Payment
from modification_models import TicketModification
from gate_models import GateEvent
from gateway_models import GatewayOrder
from gate_rules import JOURNEY_LIMIT_MINUTES
from user_models import User
from admin_rules import PROVIDERS,empty_collections,record_collection,empty_day,record_gate

ActivityCategory=Literal["tickets","payments","modifications","gates","orders"]

def date_column(column):
    # MetroFlex's PostgreSQL timestamps are timezone-aware.
    return cast(func.timezone("Asia/Kolkata",column),Date)

def within(column,period):
    return and_(column>=period.start,column<period.stop)

def station_names(db):
    return dict(db.execute(select(Station.id,Station.name)).all())

def name(stations,identifier):
    return stations.get(identifier,f"Station {identifier}")

def overview(db,period,as_of=None):
    as_of=as_of or datetime.now(timezone.utc)
    stations=station_names(db)
    days={d:empty_day(d) for d in period.days}
    provider_totals={p:empty_collections() for p in PROVIDERS}
    paid_day=date_column(Payment.created_at)
    paid_rows=db.execute(select(paid_day,Payment.provider,Payment.kind,
        func.sum(Payment.amount_paise),func.count(Payment.id))
        .where(within(Payment.created_at,period),Payment.status=="succeeded")
        .group_by(paid_day,Payment.provider,Payment.kind)).all()
    for day,provider,kind,amount,count in paid_rows:
        record_collection(provider_totals[provider],kind,amount,count)
        if kind=="refund":days[day]["historical_refund_paise"]+=int(amount)
        else:days[day][provider+"_gross_paise"]+=int(amount)
    totals={key:sum(p[key] for p in provider_totals.values()) for key in empty_collections()}
    ticket_day=date_column(Ticket.issued_at)
    for day,count in db.execute(select(ticket_day,func.count(Ticket.id))
            .where(within(Ticket.issued_at,period)).group_by(ticket_day)):
        days[day]["bookings"]=int(count)
    change_day=date_column(TicketModification.created_at)
    for day,count in db.execute(select(change_day,func.count(TicketModification.id))
            .where(within(TicketModification.created_at,period)).group_by(change_day)):
        days[day]["modifications"]=int(count)
    scope=within(TicketModification.created_at,period)
    changes=db.execute(select(
        func.count(TicketModification.id),
        func.coalesce(func.sum(case((TicketModification.additional_payment_paise>0,1),else_=0)),0),
        func.coalesce(func.sum(TicketModification.additional_payment_paise),0),
        func.coalesce(func.sum(TicketModification.simulated_refund_paise),0),
        func.coalesce(func.sum(TicketModification.refund_review_paise),0)
        ).where(scope)).one()
    gate_day=date_column(GateEvent.created_at)
    for day,direction,decision,reason,count in db.execute(select(gate_day,GateEvent.direction,
            GateEvent.decision,GateEvent.reason,func.count(GateEvent.id))
            .where(within(GateEvent.created_at,period))
            .group_by(gate_day,GateEvent.direction,GateEvent.decision,GateEvent.reason)):
        record_gate(days[day],direction,decision,reason,count)
    daily=list(days.values())
    flow={key:sum(d[key] for d in daily) for key in (
        "bookings","modifications","accepted_entries","accepted_exits","early_exits","rejected_scans")}
    flow["accepted_scans"]=flow["accepted_entries"]+flow["accepted_exits"]
    flow["recorded_scans"]=flow["accepted_scans"]+flow["rejected_scans"]
    flow["acceptance_rate"]=round(100*flow["accepted_scans"]/flow["recorded_scans"],1) if flow["recorded_scans"] else None
    rejection_count=func.count(GateEvent.id)
    rejects=[{"reason":reason,"count":int(count)} for reason,count in db.execute(
        select(GateEvent.reason,rejection_count).where(within(GateEvent.created_at,period),
        GateEvent.decision=="rejected").group_by(GateEvent.reason)
        .order_by(rejection_count.desc(),GateEvent.reason).limit(6))]
    route_count=func.count(Ticket.id)
    routes=[{"source":name(stations,src),"destination":name(stations,dest),"count":int(count)}
        for src,dest,count in db.execute(select(Ticket.source_id,Ticket.original_destination_id,route_count)
        .where(within(Ticket.issued_at,period)).group_by(Ticket.source_id,Ticket.original_destination_id)
        .order_by(route_count.desc(),Ticket.source_id,Ticket.original_destination_id).limit(8))]
    # All-time live state snapshot, intentionally not filtered by date.
    current_state=case(
        (and_(Ticket.status=="issued",Ticket.expires_at>as_of,Ticket.entered_at.is_(None),
             Ticket.exited_at.is_(None)),"ready"),
        (and_(Ticket.status=="entered",Ticket.expires_at>as_of,Ticket.entered_at.is_not(None),
             Ticket.entered_at<=as_of,Ticket.entered_at>=as_of-timedelta(minutes=JOURNEY_LIMIT_MINUTES),
             Ticket.exited_at.is_(None)),"in_journey"),
        (Ticket.status.in_(("issued","entered","expired")),"time_limit_or_invalid"),
        else_=Ticket.status)
    current={"ready":0,"in_journey":0,"completed":0,"cancelled":0,"time_limit_or_invalid":0}
    for status,count in db.execute(select(current_state,func.count(Ticket.id)).group_by(current_state)):
        current[status]=int(count)
    current["active"]=current["ready"]+current["in_journey"]
    current["registered_passengers"]=int(db.scalar(select(func.count(User.id))) or 0)
    # Gateway records are NOT counted as revenue. Current state shown for
    # orders created in period, plus separate all-time review queue.
    orders={key:0 for key in ("creating","ready","applied","review","stale")}
    for status,count in db.execute(select(GatewayOrder.status,func.count(GatewayOrder.id))
        .where(within(GatewayOrder.created_at,period)).group_by(GatewayOrder.status)):
        orders[status]=int(count)
    orders["all_time_review"]=int(db.scalar(select(func.count(GatewayOrder.id)).where(GatewayOrder.status=="review")) or 0)
    return {
        "period":{"from_date":period.start_date,"to_date":period.end_date,"timezone":"Asia/Kolkata"},
        "as_of":as_of,"demo_only":True,"currency":"INR",
        "collections":totals,"providers":provider_totals,"flow":flow,
        "modification_summary":{"total":int(changes[0]),"paid_changes":int(changes[1]),
             "free_changes":int(changes[0]-changes[1]),"additional_fare_paise":int(changes[2]),
             "historical_refund_paise":int(changes[3]),"historical_refund_review_paise":int(changes[4])},
        "current":current,"gateway_orders":orders,"daily":daily,"top_routes":routes,
        "rejection_reasons":rejects,
    }

# Explicit serializers deliberately omit passenger email, names, hashes,
# credentials, raw QR contents and signed checkout proofs.
def activity(db,period,category,limit,offset):
    stations=station_names(db)
    if category=="tickets":
        model=Ticket;stamp=Ticket.issued_at
        def serialize(row):
            return {"id":row.id,"time":row.issued_at,"source":name(stations,row.source_id),
                "original_destination":name(stations,row.original_destination_id),
                "destination":name(stations,row.destination_id),"status":row.status,
                "version":row.version,"paid_fare_paise":row.paid_fare_paise,
                "provider":row.payment_provider}
    elif category=="payments":
        model=Payment;stamp=Payment.created_at
        def serialize(row):
            return {"id":row.id,"time":row.created_at,"ticket_id":row.ticket_id,
                "kind":row.kind,"provider":row.provider,"status":row.status,"amount_paise":row.amount_paise}
    elif category=="modifications":
        model=TicketModification;stamp=TicketModification.created_at
        def serialize(row):
            return {"id":row.id,"time":row.created_at,"ticket_id":row.ticket_id,
                "previous_destination":name(stations,row.previous_destination_id),
                "new_destination":name(stations,row.new_destination_id),
                "previous_version":row.previous_version,"new_version":row.new_version,
                "additional_payment_paise":row.additional_payment_paise,
                "historical_refund_paise":row.simulated_refund_paise,"paid_after_paise":row.paid_after_paise}
    elif category=="gates":
        model=GateEvent;stamp=GateEvent.created_at
        def serialize(row):
            return {"id":row.id,"time":row.created_at,"ticket_id":row.ticket_id,
                "station":name(stations,row.station_id),"direction":row.direction,
                "status":row.decision,"reason":row.reason,"version":row.presented_version}
    elif category=="orders":
        model=GatewayOrder;stamp=GatewayOrder.created_at
        def serialize(row):
            return {"id":row.id,"time":row.created_at,"source":name(stations,row.source_id),
                "destination":name(stations,row.destination_id),"purpose":row.purpose,
                "status":row.status,"reason":row.reason,"amount_paise":row.amount_paise,
                "provider_order_id":row.provider_order_id,"provider_payment_id":row.provider_payment_id,
                "result_ticket_id":row.result_ticket_id}
    else:
        raise ValueError("Invalid activity category")
    # Fetch one extra row to detect a next page without unbounded counts.
    rows=db.scalars(select(model).where(within(stamp,period)).order_by(stamp.desc(),model.id.desc())
        .offset(offset).limit(limit+1)).all()
    return {"category":category,"offset":offset,"limit":limit,
            "has_more":len(rows)>limit,"items":[serialize(row) for row in rows[:limit]],
            "demo_only":True}
