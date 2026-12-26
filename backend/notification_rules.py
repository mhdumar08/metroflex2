"""Shared notification deadline and monetary formatting rules."""
from datetime import timedelta, timezone
from gate_rules import JOURNEY_LIMIT_MINUTES

LOOKBACK_DAYS = 90
WARNING_MINUTES = 30
IST = timezone(timedelta(hours=5,minutes=30))

def inr(paise):
    # Integer arithmetic: never round or convert money to float.
    whole,cents=divmod(abs(int(paise)),100)
    return ("-" if paise<0 else "")+f"INR {whole:,}.{cents:02d}"

def ist_time(when):
    return when.astimezone(IST).strftime("%d %b %Y, %I:%M %p IST")

def provider_label(provider):
    return {"simulated":"Local simulator","razorpay_test":"Razorpay Test Mode"}.get(provider,"Unknown demo provider")

def deadline_for(ticket):
    absolute=ticket.expires_at
    if ticket.entered_at is not None:
        journey=ticket.entered_at+timedelta(minutes=JOURNEY_LIMIT_MINUTES)
        if journey<absolute:
            return journey,"journey"
    return absolute,"ticket"

def expiry_notice(ticket,now):
    # At exactly 120 minutes the existing gate code still permits a scan;
    # absolute ticket expiration instead uses >=.
    if ticket.status not in ("issued","entered","expired") or ticket.exited_at is not None:
        return None
    if (ticket.status=="issued" and ticket.entered_at is not None
        or ticket.status=="entered" and (ticket.entered_at is None or ticket.entered_at>now)):
        return None
    deadline,stage=deadline_for(ticket)
    expired=now>deadline if stage=="journey" else now>=deadline
    if deadline<now-timedelta(days=LOOKBACK_DAYS):
        return None
    if expired:
        kind="expired";stamp=deadline
        title="Journey time limit reached" if stage=="journey" else "Ticket validity ended"
        message=("The modeled journey time limit ended at " if stage=="journey" else "The ticket validity ended at ")+ist_time(deadline)+". Gate and ticket rules remain authoritative."
    elif ticket.status!="expired" and deadline<=now+timedelta(minutes=WARNING_MINUTES):
        kind="expiry_warning";stamp=now
        title="Journey time limit approaching" if stage=="journey" else "Ticket expiry approaching"
        message=("The modeled journey deadline is " if stage=="journey" else "The ticket expiry time is ")+ist_time(deadline)+". Check the current ticket status before travelling."
    else:
        return None
    return {"event_key":kind+":"+stage+":"+ticket.id,"kind":kind,"title":title,"message":message,
            "ticket_id":ticket.id,"payment_id":None,"occurred_at":stamp}
