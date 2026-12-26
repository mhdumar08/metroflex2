"""Owner-scoped receipts over immutable successful booking/adjustment ledger rows."""
from sqlalchemy import select
from models import Station
from ticket_models import Payment,Ticket
from modification_models import TicketModification

RECEIPT_KINDS=("booking","adjustment")

def receipt_rows(user_id):
    return select(Payment,Ticket).join(Ticket,Payment.ticket_id==Ticket.id).where(
        Ticket.user_id==user_id,Payment.status=="succeeded",Payment.kind.in_(RECEIPT_KINDS))

def make_receipts(db,rows):
    if not rows:return []
    stations=dict(db.execute(select(Station.id,Station.name)).all())
    def name(identifier):return stations.get(identifier,f"Station {identifier}") if identifier is not None else None
    ids=[p.id for p,t in rows if p.kind=="adjustment"]
    by_payment={}
    if ids:
        for change in db.scalars(select(TicketModification).where(TicketModification.payment_id.in_(ids))):
            by_payment.setdefault(change.payment_id,[]).append(change)
    receipts=[]
    for payment,ticket in rows:
        # An adjustment's destination/version must come from its linked historical
        # modification, never the ticket's latest destination. If the relationship
        # is missing or ambiguous, show the ledger amount but no invented route.
        matches=[c for c in by_payment.get(payment.id,[]) if c.ticket_id==ticket.id
                 and c.additional_payment_paise==payment.amount_paise]
        change=matches[0] if len(matches)==1 else None
        booking=payment.kind=="booking"
        receipts.append({
            "id":payment.id,"ticket_id":ticket.id,"kind":payment.kind,
            "provider":payment.provider,"amount_paise":payment.amount_paise,"currency":"INR",
            "recorded_at":payment.created_at,"source":name(ticket.source_id),
            "destination":name(ticket.original_destination_id) if booking else name(change.new_destination_id) if change else None,
            "previous_destination":name(change.previous_destination_id) if change else None,
            "ticket_version":1 if booking else change.new_version if change else None,
            "fare_type":ticket.fare_type,"demo_only":True,
            "route_snapshot_available":booking or change is not None,
        })
    return receipts
