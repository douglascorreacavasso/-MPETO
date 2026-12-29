"""Testes de lógica da estação desktop sem display."""
import json
import threading
import unittest
from impeto.desktop import MissionDesktop
from impeto.core import LeaseBusy
import test_integracao_d12 as prior

class D24(unittest.TestCase):
    setUp=prior.D12.setUp
    workers=prior.D12.workers
    services=prior.D12.services
    count=prior.D12.count
    register=prior.D12.register
    policy=prior.D12.policy
    arm=prior.D12.arm
    signal=prior.D12.signal
    service=prior.D12.service
    factory=prior.D12.factory

    def test_snapshot_of_real_service_read_only(self):
        _,s=self.service(signal=False)
        paths=[self.p/x for x in ("service.db","port.db","i.db")]
        before=[p.read_bytes() for p in paths]
        r=MissionDesktop(paths[0],"s").snapshot()
        self.assertEqual((r["service"]["state"],r["portfolio"]["budget"]["reserved_steps"],len(r["portfolio"]["missions"])),("configured",0,1))
        self.assertEqual(before,[p.read_bytes() for p in paths])
        self.assertEqual(r["events"],[])

    def test_unavailable_does_not_create_journal(self):
        p=self.p/"missing.db"
        with self.assertRaises(FileNotFoundError):MissionDesktop(p,"s")
        self.assertFalse(p.exists())

    def test_pause_uses_reviewed_revision_and_no_extra_poll(self):
        _,s=self.service(interval_ms=20);self.workers(self.m)
        entered=threading.Event();release=threading.Event()
        def services(m):
            entered.set()
            if not release.wait(15):raise RuntimeError("timeout")
            return self.services(m)
        s.start(lambda:self.factory(services),approved=True)
        try:
            self.assertTrue(entered.wait(10));model=MissionDesktop(self.p/"service.db","s")
            r=model.snapshot();self.assertTrue(r["portfolio"]["budget"]["inflight"])
            rev=r["service"]["revision"]
            with self.assertRaises(PermissionError):model.stop(rev)
            with self.assertRaises(LeaseBusy):model.stop("stale",approved=True)
            self.assertTrue(model.stop(rev,approved=True)["stop_requested"])
            with self.assertRaises(LeaseBusy):model.stop(rev,approved=True)
        finally:release.set()
        self.assertEqual(s.join(20)["state"],"stopped")
        r=model.snapshot();self.assertEqual(r["service"]["polls"],1)
        self.assertEqual(r["portfolio"]["budget"]["reserved_steps"],1)
        self.assertEqual(self.count(self.m),1)

    def test_changed_rule_digest_refused(self):
        e,s=self.service(signal=False)
        with e.db:e.db.execute("UPDATE event_rules SET policy=? WHERE id='r'",(json.dumps(self.policy(tick_limit=2)),))
        with self.assertRaises(PermissionError):MissionDesktop(self.p/"service.db","s").snapshot()
