"""Read-only security monitoring. Restricted to the separately authenticated admin."""
from typing import Literal
from fastapi import APIRouter, Depends, Query
from sqlalchemy import select,func,case,cast,String
from sqlalchemy.orm import Session
from database import get_db
from admin_api import get_admin,selected_period
from admin_models import AdminAccount
from security_models import SecurityEvent as E

router=APIRouter(prefix="/admin/security",tags=["Security monitoring (read only)"])
Category=Literal["auth","gate","payment","access","rate","admin","validation","system"]
Severity=Literal["info","warning","high"]

def period_filter(period):
    return (E.occurred_at>=period.start,E.occurred_at<period.stop)

@router.get("/overview")
def overview(admin:AdminAccount=Depends(get_admin),period=Depends(selected_period),db:Session=Depends(get_db)):
    where=period_filter(period)
    def count(*conditions):
        return db.scalar(select(func.count()).select_from(E).where(*where,*conditions))
    categories=[{"category":cat,"count":n} for cat,n in db.execute(
        select(E.category,func.count()).where(*where).group_by(E.category).order_by(func.count().desc(),E.category))]
    signals=[]
    # Each aggregation is restricted to the selected period. A signal is a review prompt, not proof.
    for kind,subject,threshold,conditions in (
        ("Repeated rejected gate scans",cast(E.actor_id,String),3,(E.actor_role=="passenger",E.actor_id.is_not(None),E.category=="gate",E.outcome=="denied",E.severity!="info")),
        ("Repeated high-priority payment signals",cast(E.actor_id,String),2,(E.actor_role=="passenger",E.actor_id.is_not(None),E.category=="payment",E.severity=="high")),
        ("Repeated rejected login attempts",E.account_ref,5,(E.account_ref.is_not(None),E.category=="auth",E.code=="LOGIN_REJECTED")),
    ):
        n=func.count()
        rows=db.execute(select(subject,n,func.max(E.occurred_at)).where(*where,*conditions)
            .group_by(subject).having(n>=threshold).order_by(n.desc(),subject).limit(10))
        for identity,total,latest in rows:
            signals.append({"type":kind,"subject":("Account ref "+identity if kind.endswith("login attempts") else "Passenger #"+identity),
                            "count":total,"latest":latest,"threshold":threshold})
    signals.sort(key=lambda item:(item["count"],item["latest"]),reverse=True)
    return {"total":count(),"high":count(E.severity=="high"),"denied":count(E.outcome=="denied",E.category!="rate"),
            "rate_limit_windows":count(E.category=="rate"),"categories":categories,"signals":signals[:20],
            "demo_only":True,"signal_only":True}

@router.get("/events")
def events(category:Category|None=None,severity:Severity|None=None,
           limit:int=Query(default=20,ge=1,le=100),offset:int=Query(default=0,ge=0,le=100000),
           admin:AdminAccount=Depends(get_admin),period=Depends(selected_period),db:Session=Depends(get_db)):
    filters=list(period_filter(period))
    if category: filters.append(E.category==category)
    if severity: filters.append(E.severity==severity)
    rows=db.scalars(select(E).where(*filters).order_by(E.occurred_at.desc(),E.id).limit(limit+1).offset(offset)).all()
    return {"items":[{"id":r.id,"request_id":r.request_id,"time":r.occurred_at,"category":r.category,
        "severity":r.severity,"outcome":r.outcome,"operation":r.operation,"code":r.code,
        "actor_role":r.actor_role,"actor_id":r.actor_id,"client_ref":r.client_ref,
        "account_ref":r.account_ref,"status_code":r.status_code} for r in rows[:limit]],
        "has_more":len(rows)>limit,"demo_only":True}
