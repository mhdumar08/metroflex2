"""Provision admin accounts from a trusted local terminal, never public signup."""
import argparse
import getpass
import os
import secrets
from pathlib import Path
from dotenv import set_key
from email_validator import validate_email, EmailNotValidError
from sqlalchemy import select
from sqlalchemy.orm import Session
from sqlalchemy.exc import IntegrityError

from database import engine
from admin_models import AdminAccount
from admin_security import admin_secret, AdminConfigurationError, SECRET_NAME, hash_password

def main():
    parser=argparse.ArgumentParser(description="MetroFlex read-only administrator provisioning")
    group=parser.add_mutually_exclusive_group()
    group.add_argument("--reset-password",action="store_true")
    group.add_argument("--disable",action="store_true")
    group.add_argument("--enable",action="store_true")
    args=parser.parse_args()
    env=Path(__file__).with_name(".env")
    if not env.is_file():
        raise SystemExit("Existing backend/.env not found. Finish earlier phases first.")
    try:
        email=validate_email(input("Admin email: ").strip(),check_deliverability=False).normalized.casefold()
    except EmailNotValidError:
        raise SystemExit("Invalid email address.")
    if len(email)>254:
        raise SystemExit("Email too long.")
    with Session(engine) as db:
        account=db.scalar(select(AdminAccount).where(AdminAccount.email==email).with_for_update())
        if args.disable or args.enable:
            if account is None: raise SystemExit("Admin account not found.")
            account.is_active=bool(args.enable)
            account.session_version+=1
            db.commit()
            print("Admin " + ("enabled" if args.enable else "disabled") + ". Old sessions revoked.")
            return
        if args.reset_password and account is None:
            raise SystemExit("Admin account not found.")
        if not args.reset_password and account:
            raise SystemExit("Admin already exists. Use --reset-password if needed.")
        name=account.full_name if account else input("Admin full name: ").strip()
        if not name or len(name)>100:
            raise SystemExit("Name must contain 1–100 characters.")
        password=getpass.getpass("Admin password (minimum 14 characters; hidden): ")
        repeat=getpass.getpass("Confirm password (hidden): ")
        if password!=repeat or not 14<=len(password)<=128:
            raise SystemExit("Passwords must match and contain 14–128 characters.")
        if not os.environ.get(SECRET_NAME):
            key=secrets.token_urlsafe(48)
            set_key(str(env), SECRET_NAME, key)
            os.environ[SECRET_NAME]=key
        try:
            admin_secret()
        except AdminConfigurationError as error:
            raise SystemExit(str(error)+"; remove only the invalid admin secret from .env, then rerun.")
        hashed=hash_password(password)
        if account:
            account.password_hash=hashed;account.session_version+=1
        else:
            db.add(AdminAccount(full_name=name,email=email,password_hash=hashed,is_active=True))
        try:
            db.commit()
        except IntegrityError:
            db.rollback()
            raise SystemExit("Admin account already exists.")
    print("Admin account ready. Sign in at /admin after restarting the backend.")
    print("Keep backend/.env and your admin password private.")

if __name__=="__main__":main()
