"""Passenger-only demo receipt listing and PDF download."""
from uuid import UUID
from fastapi import APIRouter,Depends,HTTPException,Query,Response
from sqlalchemy.orm import Session
from database import get_db
from auth_api import get_current_user
from user_models import User
from ticket_models import Payment,Ticket
from receipt_service import receipt_rows,make_receipts
from receipt_pdf import render_receipt

def no_cache(response:Response):response.headers["Cache-Control"]="no-store"

router=APIRouter(prefix="/receipts",tags=["Passenger digital receipts"],dependencies=[Depends(no_cache)])

@router.get("")
def receipts(ticket_id:UUID|None=None,limit:int=Query(default=20,ge=1,le=100),
             offset:int=Query(default=0,ge=0,le=100000),
             user:User=Depends(get_current_user),db:Session=Depends(get_db)):
    stmt=receipt_rows(user.id)
    if ticket_id is not None:
        # Unknown/foreign ticket always returns the same empty list.
        stmt=stmt.where(Ticket.id==str(ticket_id))
    rows=db.execute(stmt.order_by(Payment.created_at.desc(),Payment.id.desc()).offset(offset).limit(limit+1)).all()
    return {"items":make_receipts(db,rows[:limit]),"has_more":len(rows)>limit,"demo_only":True}

@router.get("/{payment_id}/pdf",response_class=Response)
def receipt_pdf(payment_id:UUID,user:User=Depends(get_current_user),db:Session=Depends(get_db)):
    rows=db.execute(receipt_rows(user.id).where(Payment.id==str(payment_id))).all()
    if not rows:raise HTTPException(404,"Receipt not found")
    data=make_receipts(db,rows)[0]
    payload=render_receipt(data)
    return Response(payload,media_type="application/pdf",headers={
        "Cache-Control":"no-store",
        "Content-Disposition":f'attachment; filename="MetroFlex-DEMO-receipt-{payment_id}.pdf"',
        "X-Content-Type-Options":"nosniff",
    })
