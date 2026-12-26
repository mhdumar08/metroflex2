"""Date boundaries and accounting semantics for the read-only operations dashboard."""
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta, timezone

IST = timezone(timedelta(hours=5, minutes=30))
MAX_DAYS = 90
PROVIDERS = ("simulated","razorpay_test")

@dataclass(frozen=True)
class Period:
    start_date: date
    end_date: date
    start: datetime
    stop: datetime
    days: tuple

def analytics_period(from_date=None,to_date=None,now=None):
    current=(now or datetime.now(timezone.utc)).astimezone(IST).date()
    end=to_date or current
    start=from_date or end-timedelta(days=6)
    span=(end-start).days+1
    if not 1<=span<=MAX_DAYS or end>current:
        raise ValueError("Choose 1–90 days ending on or before today (IST).")
    return Period(start,end,datetime.combine(start,time.min,IST),
        datetime.combine(end+timedelta(days=1),time.min,IST),
        tuple(start+timedelta(days=i) for i in range(span)))

def empty_collections():
    return {"booking_paise":0,"topup_paise":0,"refund_paise":0,"gross_paise":0,
            "net_paise":0,"successful_collections":0}

def record_collection(bucket,kind,amount,count):
    """Rows come from successful payment ledger entries; refunds subtract, not add."""
    amount=int(amount);count=int(count)
    if kind=="booking":
        bucket["booking_paise"]+=amount
    elif kind=="adjustment":
        bucket["topup_paise"]+=amount
    elif kind=="refund":
        bucket["refund_paise"]+=amount
    else:
        raise ValueError("Unexpected payment kind")
    if kind in ("booking","adjustment"):
        bucket["gross_paise"]+=amount;bucket["successful_collections"]+=count
    bucket["net_paise"]=bucket["gross_paise"]-bucket["refund_paise"]

def empty_day(day):
    return {"date":day.isoformat(),"simulated_gross_paise":0,"razorpay_test_gross_paise":0,
            "historical_refund_paise":0,"bookings":0,"modifications":0,
            "accepted_entries":0,"accepted_exits":0,"early_exits":0,"rejected_scans":0}

def record_gate(bucket,direction,decision,reason,count):
    count=int(count)
    if decision=="rejected":
        bucket["rejected_scans"]+=count
    elif decision=="accepted" and direction=="entry":
        bucket["accepted_entries"]+=count
    elif decision=="accepted" and direction=="exit":
        bucket["accepted_exits"]+=count
        if reason=="EARLY_EXIT_ACCEPTED_NO_REFUND":
            bucket["early_exits"]+=count
