import os
import secrets
import unittest
from datetime import datetime,date,timezone,timedelta
from unittest.mock import patch
import jwt
from admin_rules import (analytics_period,empty_collections,record_collection,empty_day,record_gate,IST)
from admin_security import (admin_secret,AdminConfigurationError,create_admin_token,decode_admin_token,
                            LoginThrottle,SECRET_NAME,AUDIENCE,ISSUER)
from auth_security import create_access_token,decode_access_token

class AdminRuleTests(unittest.TestCase):
    def setUp(self):
        self.now=datetime(2026,12,26,10,tzinfo=timezone.utc)
    def test_default_period_and_ist_boundary(self):
        p=analytics_period(now=self.now)
        self.assertEqual((p.start_date,p.end_date),(date(2026,12,20),date(2026,12,26)))
        self.assertEqual(len(p.days),7)
        self.assertEqual(p.start.astimezone(timezone.utc),datetime(2026,12,19,18,30,tzinfo=timezone.utc))
        self.assertEqual(p.stop.astimezone(timezone.utc),datetime(2026,12,26,18,30,tzinfo=timezone.utc))
    def test_ist_day_rollover(self):
        p=analytics_period(now=datetime(2026,12,26,18,31,tzinfo=timezone.utc))
        self.assertEqual(p.end_date,date(2026,12,27))
    def test_inclusive_range_validation(self):
        today=self.now.date()
        p=analytics_period(today-timedelta(days=89),today,now=self.now)
        self.assertEqual(len(p.days),90)
        for start,end in [(today-timedelta(days=90),today),(today+timedelta(days=1),today),(today,today+timedelta(days=1))]:
            with self.assertRaises(ValueError):analytics_period(start,end,now=self.now)
    def test_payment_ledger_math(self):
        bucket=empty_collections()
        record_collection(bucket,"booking",2400,1)
        record_collection(bucket,"adjustment",800,1)
        record_collection(bucket,"refund",400,1)
        self.assertEqual(bucket,{"booking_paise":2400,"topup_paise":800,"refund_paise":400,
                                 "gross_paise":3200,"net_paise":2800,"successful_collections":2})
    def test_historical_refund_can_make_negative_net(self):
        bucket=empty_collections()
        record_collection(bucket,"refund",800,1)
        self.assertEqual(bucket["net_paise"],-800)
        self.assertEqual(bucket["gross_paise"],0)
    def test_gates_early_is_subset_of_accepted_exits(self):
        day=empty_day(self.now.date())
        record_gate(day,"entry","accepted","ENTRY_ACCEPTED",2)
        record_gate(day,"exit","accepted","EARLY_EXIT_ACCEPTED_NO_REFUND",1)
        record_gate(day,"exit","accepted","EXIT_ACCEPTED",3)
        record_gate(day,"exit","rejected","EXIT_STATION_NOT_ON_BOOKED_ROUTE",2)
        self.assertEqual((day["accepted_entries"],day["accepted_exits"],day["early_exits"],day["rejected_scans"]),(2,4,1,2))
    def test_login_throttle_rolls_window(self):
        clock=[0]
        throttle=LoginThrottle(max_attempts=2,window_seconds=60,clock=lambda:clock[0])
        self.assertTrue(throttle.admit());self.assertTrue(throttle.admit())
        self.assertFalse(throttle.admit())
        clock[0]=60
        self.assertTrue(throttle.admit())

class AdminSecurityTests(unittest.TestCase):
    def setUp(self):
        self.admin=secrets.token_urlsafe(48)
        self.passenger=secrets.token_urlsafe(48)
        env=patch.dict(os.environ,{SECRET_NAME:self.admin,"METROFLEX_JWT_SECRET":self.passenger,
                                   "METROFLEX_TICKET_SECRET":secrets.token_urlsafe(48)})
        env.start();self.addCleanup(env.stop)
    def test_separate_secret_required(self):
        self.assertEqual(admin_secret(),self.admin)
        for value in ("","weak",self.passenger):
            with patch.dict(os.environ,{SECRET_NAME:value}):
                with self.assertRaises(AdminConfigurationError):admin_secret()
    def test_admin_token_roundtrip(self):
        self.assertEqual(decode_admin_token(create_admin_token(1,2)),(1,2))
    def test_cross_role_rejection(self):
        with self.assertRaises(jwt.InvalidTokenError):decode_admin_token(create_access_token(1))
        with self.assertRaises(jwt.InvalidTokenError):decode_access_token(create_admin_token(1,1))
    def test_forged_expired_or_wrong_purpose(self):
        now=datetime.now(timezone.utc)
        base={"sub":"1","ver":1,"iss":ISSUER,"aud":AUDIENCE,"iat":now-timedelta(hours=1),
              "exp":now+timedelta(minutes=1),"purpose":"admin-access"}
        for claim,key in [({**base,"exp":now-timedelta(seconds=1)},self.admin),
                          ({**base,"purpose":"passenger-access"},self.admin),
                          ({**base,"ver":True},self.admin),({**base,"sub":"abc"},self.admin),
                          (base,self.passenger)]:
            with self.assertRaises(jwt.InvalidTokenError):
                decode_admin_token(jwt.encode(claim,key,algorithm="HS256"))
    def test_invalid_identity_rejected(self):
        for identity,version in [(0,1),(True,1),(1,0),(1,True)]:
            with self.assertRaises(ValueError):create_admin_token(identity,version)

if __name__=="__main__":unittest.main()
