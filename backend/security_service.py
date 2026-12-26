"""Database-backed shared admission rules and minimal security event persistence."""
import os
from contextvars import ContextVar
from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4
from math import ceil
from dotenv import load_dotenv
from fastapi import HTTPException
from sqlalchemy import select, func, case
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session
from sqlalchemy.exc import SQLAlchemyError
from database import engine
from security_models import SecurityRateBucket, SecurityEvent
from security_rules import (fingerprint,window_start,classify,PEER,PEER_LOGIN,REGISTER,
    PASSENGER_LOGIN,ADMIN_LOGIN,PASSENGER,ADMIN,GATE,PAYMENT)

load_dotenv(Path(__file__).with_name(".env"))
SECRET_NAME = "METROFLEX_SECURITY_SECRET"
current_state = ContextVar("metroflex_security_state", default=None)

def security_secret():
    value=os.environ.get(SECRET_NAME,"")
    if len(value)<43 or any(value==os.environ.get(k) for k in (
        "METROFLEX_JWT_SECRET","METROFLEX_ADMIN_SECRET","METROFLEX_TICKET_SECRET","RAZORPAY_KEY_SECRET")):
        raise RuntimeError("Run python init_security_db.py to configure a separate security secret.")
    return value

def ref(namespace,value):
    return fingerprint(security_secret(),namespace,value)

def consume(rules):
    """One atomic UPSERT per rule, committed even when the request is rejected.
    A fixed-window boundary can allow a burst spanning adjacent windows.
    """
    violation=None
    # Consistent lock ordering; never store raw peer or account identifiers.
    items=sorted((ref("bucket:"+rule.name,subject),rule) for rule,subject in rules)
    with Session(engine) as db:
        now=db.scalar(select(func.clock_timestamp()))
        for key,rule in items:
            start=window_start(now,rule.seconds)
            row=SecurityRateBucket
            stmt=insert(row).values(key=key,rule=rule.name,window_start=start,attempts=1,updated_at=now)
            stmt=stmt.on_conflict_do_update(index_elements=[row.key],set_={
                "attempts":case((row.window_start>=start,func.least(row.attempts+1,rule.limit+1)),else_=1),
                "window_start":func.greatest(row.window_start,start),
                "updated_at":func.greatest(row.updated_at,now),
            }).returning(row.attempts,row.window_start)
            attempts,actual_start=db.execute(stmt).one()
            if attempts>rule.limit and violation is None:
                retry=max(1,ceil(actual_start.timestamp()+rule.seconds-now.timestamp()))
                violation=(rule.name,retry,ref("limit-event",key+":"+actual_start.isoformat()))
        db.commit()
    return violation

def apply_limits(state,rules):
    try:
        violation=consume(rules)
    except SQLAlchemyError:
        raise HTTPException(503,"Security admission service unavailable. Try again later.") from None
    if violation:
        state["limited"],retry,state["dedupe_key"]=violation
        raise HTTPException(429,f"Too many requests. Try again in {retry} seconds.",
                            headers={"Retry-After":str(retry)})

def admit_peer(state,peer):
    rules=[(PEER,peer)]
    if state["operation"] in ("passenger_login","admin_login"): rules.append((PEER_LOGIN,peer))
    if state["operation"]=="registration": rules.append((REGISTER,peer))
    apply_limits(state,rules)

def request_state(request):
    state=request.scope.get("state",{})
    if not state.get("request_id"):
        raise HTTPException(503,"Security middleware not installed. Complete the Phase 18 main.py setup.")
    return state

def guard_login(request,role,email):
    state=request_state(request)
    subject=role+":"+str(email).casefold()
    state["account_ref"]=ref("account",subject)[:20]
    apply_limits(state,[(ADMIN_LOGIN if role=="admin" else PASSENGER_LOGIN,subject)])

def set_actor(request,role,actor_id):
    state=request_state(request)
    state["actor_role"]=role
    state["actor_id"]=actor_id

def guard_actor(request,role,actor_id):
    set_actor(request,role,actor_id)
    state=request.scope["state"]
    op=state.get("operation")
    rules=[(ADMIN if role=="admin" else PASSENGER,str(actor_id))]
    if role=="passenger":
        if op in ("gate_entry","gate_exit"): rules.append((GATE,str(actor_id)))
        if op in ("payment_write","ticket_booking","ticket_modify"): rules.append((PAYMENT,str(actor_id)))
    apply_limits(state,rules)

def note_payment_review():
    state=current_state.get()
    if state is not None: state["payment_review"]=True

def record_event(state,status):
    event=classify(state["operation"],status,state.get("safe_detail"),state.get("payment_review",False),state.get("limited"))
    if event is None: return
    category,severity,outcome,code=event
    stmt=insert(SecurityEvent).values(
        id=str(uuid4()),request_id=state["request_id"],occurred_at=datetime.now(timezone.utc),
        category=category,severity=severity,outcome=outcome,operation=state["operation"],code=code,
        actor_role=state.get("actor_role","anonymous"),actor_id=state.get("actor_id"),
        client_ref=state["client_ref"],account_ref=state.get("account_ref"),
        status_code=status,dedupe_key=state.get("dedupe_key"))
    stmt=stmt.on_conflict_do_nothing(index_elements=[SecurityEvent.dedupe_key])
    with Session(engine) as db:
        db.execute(stmt);db.commit()
