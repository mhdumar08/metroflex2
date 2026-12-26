"""Authenticated per-passenger notification projection and read state."""
from datetime import datetime,timezone
from uuid import UUID
from fastapi import APIRouter,Depends,HTTPException,Query,Response
from sqlalchemy import select,update,func
from sqlalchemy.orm import Session
from database import get_db
from auth_api import get_current_user
from user_models import User
from notification_models import PassengerNotification as N
from notification_service import sync_notifications,count_unread,recent
from notification_rules import LOOKBACK_DAYS

def no_cache(response:Response):
    response.headers["Cache-Control"]="no-store"

router=APIRouter(prefix="/notifications",tags=["Passenger notifications"],dependencies=[Depends(no_cache)])

def now():return datetime.now(timezone.utc)

def item(row):
    return {"id":row.id,"kind":row.kind,"title":row.title,"message":row.message,
            "ticket_id":row.ticket_id,"payment_id":row.payment_id,"occurred_at":row.occurred_at,"read_at":row.read_at}

@router.post("/sync")
def sync(user:User=Depends(get_current_user),db:Session=Depends(get_db)):
    return sync_notifications(db,user.id)

@router.get("")
def inbox(unread_only:bool=False,limit:int=Query(default=20,ge=1,le=100),
          offset:int=Query(default=0,ge=0,le=100000),
          user:User=Depends(get_current_user),db:Session=Depends(get_db)):
    stamp=now();scope=[N.user_id==user.id,N.occurred_at>=recent(stamp),N.occurred_at<=stamp]
    if unread_only:scope.append(N.read_at.is_(None))
    rows=db.scalars(select(N).where(*scope).order_by(N.occurred_at.desc(),N.id.desc()).offset(offset).limit(limit+1)).all()
    return {"items":[item(row) for row in rows[:limit]],"has_more":len(rows)>limit,
            "unread_count":count_unread(db,user.id,stamp),"lookback_days":LOOKBACK_DAYS,"demo_only":True}

@router.post("/read-all")
def read_all(user:User=Depends(get_current_user),db:Session=Depends(get_db)):
    stamp=now()
    result=db.execute(update(N).where(N.user_id==user.id,N.occurred_at>=recent(stamp),N.occurred_at<=stamp,N.read_at.is_(None)).values(read_at=stamp))
    db.commit()
    return {"marked_read":result.rowcount,"unread_count":count_unread(db,user.id,stamp)}

@router.post("/{notification_id}/read")
def mark_read(notification_id:UUID,user:User=Depends(get_current_user),db:Session=Depends(get_db)):
    stamp=now()
    row=db.scalar(select(N).where(N.id==str(notification_id),N.user_id==user.id,N.occurred_at>=recent(stamp),N.occurred_at<=stamp).with_for_update())
    if row is None:raise HTTPException(404,"Notification not found")
    if row.read_at is None:row.read_at=stamp
    db.commit()
    return {"id":str(notification_id),"read_at":row.read_at,"unread_count":count_unread(db,user.id,stamp)}
