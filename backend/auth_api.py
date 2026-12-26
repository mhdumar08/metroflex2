"""Local passenger registration, login and authenticated profile."""
from datetime import datetime
import secrets

import jwt
from fastapi import APIRouter, Depends, HTTPException, status, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel, ConfigDict, EmailStr, Field, SecretStr, field_validator
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from database import get_db
from security_service import guard_login, guard_actor, set_actor
from user_models import User
from auth_security import (
    hash_password, verify_password, create_access_token, decode_access_token,
    ACCESS_MINUTES, secret_key,
)

# Fail at startup if configuration has not been completed.
secret_key()
router = APIRouter(prefix="/auth", tags=["Passenger authentication"])
bearer = HTTPBearer(auto_error=False)
DUMMY_HASH = hash_password(secrets.token_urlsafe(32))

class RegisterRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    full_name: str = Field(min_length=1, max_length=100)
    email: EmailStr
    password: SecretStr = Field(min_length=12, max_length=128)

    @field_validator("full_name")
    @classmethod
    def clean_name(cls, name):
        name = name.strip()
        if not name:
            raise ValueError("Name cannot be blank")
        return name

class LoginRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    email: EmailStr
    password: SecretStr = Field(min_length=1, max_length=128)

class PassengerProfile(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    full_name: str
    email: EmailStr
    is_active: bool
    created_at: datetime

class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    expires_in: int = ACCESS_MINUTES * 60

def normalize_email(email):
    # MetroFlex account IDs are case-insensitive emails.
    return str(email).casefold()

def invalid_credentials():
    return HTTPException(status_code=401, detail="Invalid or expired credentials",
                         headers={"WWW-Authenticate": "Bearer"})

@router.post("/register", response_model=PassengerProfile, status_code=201)
def register(request: RegisterRequest, db: Session = Depends(get_db)):
    email = normalize_email(request.email)
    if len(email) > 254:
        raise HTTPException(422, "Email too long")
    if db.scalar(select(User.id).where(User.email == email)) is not None:
        raise HTTPException(409, "Email already registered")
    passenger = User(full_name=request.full_name, email=email,
                     password_hash=hash_password(request.password.get_secret_value()),
                     is_active=True)
    try:
        db.add(passenger)
        db.commit()
        db.refresh(passenger)
    except IntegrityError:
        db.rollback()
        if db.scalar(select(User.id).where(User.email == email)) is not None:
            raise HTTPException(409, "Email already registered")
        raise
    return passenger

@router.post("/login", response_model=TokenResponse)
def login(request: LoginRequest, http_request: Request, db: Session = Depends(get_db)):
    guard_login(http_request, "passenger", request.email)
    passenger = db.scalar(select(User).where(User.email == normalize_email(request.email)))
    valid = verify_password(request.password.get_secret_value(),
                            passenger.password_hash if passenger else DUMMY_HASH)
    if passenger is None or not valid or not passenger.is_active:
        raise invalid_credentials()
    set_actor(http_request, "passenger", passenger.id)
    return TokenResponse(access_token=create_access_token(passenger.id))

def get_current_user(
    http_request: Request,
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer),
    db: Session = Depends(get_db),
):
    if credentials is None or credentials.scheme.lower() != "bearer":
        raise invalid_credentials()
    try:
        user_id = decode_access_token(credentials.credentials)
    except jwt.InvalidTokenError:
        raise invalid_credentials()
    passenger = db.get(User, user_id)
    if passenger is None or not passenger.is_active:
        raise invalid_credentials()
    guard_actor(http_request, "passenger", passenger.id)
    return passenger

@router.get("/me", response_model=PassengerProfile)
def me(passenger: User = Depends(get_current_user)):
    return passenger
