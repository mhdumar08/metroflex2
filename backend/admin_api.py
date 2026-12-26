"""Read-only operations API, with separate local administrator authentication."""
from datetime import date
import secrets
import jwt
from fastapi import APIRouter,Depends,HTTPException,Query,Response,Request
from fastapi.security import HTTPBearer,HTTPAuthorizationCredentials
from pydantic import BaseModel,ConfigDict,EmailStr,Field,SecretStr
from sqlalchemy import select
from sqlalchemy.orm import Session
from database import get_db
from security_service import guard_login,guard_actor,set_actor
from admin_models import AdminAccount
from admin_security import (AdminConfigurationError,admin_secret,hash_password,verify_password,
    create_admin_token,decode_admin_token,ACCESS_MINUTES)
from admin_rules import analytics_period
from admin_analytics import ActivityCategory,overview,activity

def no_cache(response:Response):
    response.headers["Cache-Control"]="no-store"

router=APIRouter(prefix="/admin",tags=["Admin (read only)"],dependencies=[Depends(no_cache)])
admin_bearer=HTTPBearer(auto_error=False,scheme_name="MetroFlexAdminBearer")
DUMMY_HASH=hash_password(secrets.token_urlsafe(48))

class LoginRequest(BaseModel):
    model_config=ConfigDict(extra="forbid")
    email:EmailStr
    password:SecretStr=Field(min_length=1,max_length=128)

def unauthorized():
    return HTTPException(401,"Invalid or expired admin credentials",headers={"WWW-Authenticate":"Bearer"})
def configured():
    try:admin_secret()
    except AdminConfigurationError:raise HTTPException(503,"Admin is not configured. Run configure_admin.py") from None
def get_admin(http_request:Request,credentials:HTTPAuthorizationCredentials|None=Depends(admin_bearer),
              db:Session=Depends(get_db)):
    if credentials is None or credentials.scheme.lower()!="bearer":raise unauthorized()
    configured()
    try:admin_id,version=decode_admin_token(credentials.credentials)
    except jwt.InvalidTokenError:raise unauthorized() from None
    admin=db.get(AdminAccount,admin_id)
    if admin is None or not admin.is_active or admin.session_version!=version:
        raise unauthorized()
    guard_actor(http_request,"admin",admin.id)
    return admin

@router.post("/login")
def login(request:LoginRequest,http_request:Request,db:Session=Depends(get_db)):
    configured()
    guard_login(http_request,"admin",request.email)
    admin=db.scalar(select(AdminAccount).where(AdminAccount.email==str(request.email).casefold()))
    valid=verify_password(request.password.get_secret_value(),admin.password_hash if admin else DUMMY_HASH)
    if not valid or admin is None or not admin.is_active:raise unauthorized()
    set_actor(http_request,"admin",admin.id)
    return {"access_token":create_admin_token(admin.id,admin.session_version),
            "token_type":"bearer","expires_in":ACCESS_MINUTES*60}

@router.get("/me")
def me(admin:AdminAccount=Depends(get_admin)):
    return {"full_name":admin.full_name,"role":"read_only_admin"}

def selected_period(from_date:date|None=Query(default=None),to_date:date|None=Query(default=None)):
    try:return analytics_period(from_date,to_date)
    except ValueError as error:raise HTTPException(400,str(error)) from None

@router.get("/analytics")
def analytics(admin:AdminAccount=Depends(get_admin),period=Depends(selected_period),db:Session=Depends(get_db)):
    return overview(db,period)

@router.get("/activity/{category}")
def list_activity(category:ActivityCategory,limit:int=Query(default=20,ge=1,le=100),
                  offset:int=Query(default=0,ge=0,le=100000),
                  admin:AdminAccount=Depends(get_admin),period=Depends(selected_period),db:Session=Depends(get_db)):
    return activity(db,period,category,limit,offset)
