"""Configure local MetroFlex payment mode without printing or uploading secrets."""
import argparse
import getpass
import re
from pathlib import Path
from dotenv import set_key

def main():
    parser=argparse.ArgumentParser(description="MetroFlex test-only payment configuration")
    parser.add_argument("--simulated", action="store_true", help="Use the local simulator; keep saved test keys")
    args=parser.parse_args()
    env=Path(__file__).with_name(".env")
    if not env.is_file():
        raise SystemExit("Existing backend/.env is missing. Configure the earlier phases first.")
    if args.simulated:
        set_key(str(env),"METROFLEX_PAYMENT_MODE","simulated")
        print("Local payment simulator enabled. Restart FastAPI.")
        return
    print("Enter only Razorpay Test Mode credentials. Never use live keys.")
    key=input("Test Key ID (rzp_test_...): ").strip()
    if not re.fullmatch(r"rzp_test_[A-Za-z0-9]+",key):
        raise SystemExit("A valid rzp_test_ Key ID is required. No settings were changed.")
    secret=getpass.getpass("Test Key Secret (hidden): ").strip()
    if not secret or len(secret)>256 or any(c.isspace() for c in secret):
        raise SystemExit("Invalid or missing secret. No settings were changed.")
    set_key(str(env),"RAZORPAY_KEY_ID",key)
    set_key(str(env),"RAZORPAY_KEY_SECRET",secret)
    set_key(str(env),"METROFLEX_PAYMENT_MODE","razorpay_test")
    print("Test Mode selected. Restart FastAPI and reload the passenger portal.")
    print("Keep backend/.env private. No real payment or refund is supported.")

if __name__=="__main__":main()
