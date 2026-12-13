import datetime as dt
import unittest
from nas_read_watchdog import classify


class ReaderLifecycleTests(unittest.TestCase):
    scope = {'expiry': '20261215151324Z'}
    now = dt.datetime(2026,12,13,15,30,tzinfo=dt.timezone.utc)

    def test_retired_absent_quiet(self):
        self.assertFalse(classify(self.scope,False,{'key_active':False},self.now)['alert'])

    def test_retired_reappeared_alarm(self):
        self.assertTrue(classify(self.scope,True,{'key_active':False},self.now)['alert'])

    def test_missing_live_key_alarm(self):
        self.assertTrue(classify(self.scope,False,None,self.now)['alert'])

    def test_healthy_active_key_quiet(self):
        self.assertFalse(classify(self.scope,True,None,self.now)['alert'])

    def test_expiring_key_alarm(self):
        now=dt.datetime(2026,12,15,15,0,tzinfo=dt.timezone.utc)
        self.assertTrue(classify(self.scope,True,None,now)['alert'])

    def test_expired_key_alarm_unless_retired_absent(self):
        now=dt.datetime(2026,12,16,15,0,tzinfo=dt.timezone.utc)
        self.assertTrue(classify(self.scope,True,None,now)['alert'])
        self.assertFalse(classify(self.scope,False,{'key_active':False},now)['alert'])


if __name__=='__main__':unittest.main()
