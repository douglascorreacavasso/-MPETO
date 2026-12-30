"""Sessão de host D26: prova, sinal e serviço finito sem autoridade por texto."""
import unittest
import sqlite3
from unittest.mock import patch
from impeto.gerente import GerenteHost,SOURCE,EVENT_TYPE
from impeto.events import EventSupervisor
from impeto.local_service import LocalEventService
import test_integracao_d12 as prior
from test_integracao_d25 import pedido

class D26(unittest.TestCase):
    setUp=prior.D12.setUp
    workers=prior.D12.workers
    services=prior.D12.services
    count=prior.D12.count
    register=prior.D12.register
    policy=prior.D12.policy
    arm=prior.D12.arm
    factory=prior.D12.factory

    def bind(self):
        e=self.register(steps=3)
        self.arm(e,source=SOURCE,event_type=EVENT_TYPE,max_events=1,tick_limit=3)
        s=LocalEventService(self.p/"service.db","s")
        s.configure(e,"r",max_polls=10,interval_ms=10,approved=True)
        self.addCleanup(lambda:s.join(30))
        return e,s

    def test_provision_review_no_signal_and_stale_denied(self):
        e,s=self.bind()
        with self.assertRaises(PermissionError):GerenteHost(s,self.factory,pedido(),self.m)
        h=GerenteHost(s,self.factory,pedido(),self.m,approved=True)
        r=h.review()
        self.assertEqual(h.status()["event"]["status"],"not_admitted")
        self.assertEqual(s.report()["state"],"configured")
        for rev,a in [(r["revision"],False),("alterada",True)]:
            with self.assertRaises(PermissionError):h.confirm(rev,approved=a)
        self.assertEqual(e.report("r")["events"],[])

    def test_real_completion_and_replay(self):
        e,s=self.bind();self.workers(self.m)
        h=GerenteHost(s,self.factory,pedido(),self.m,approved=True)
        r=h.review()
        a=h.confirm(r["revision"],approved=True)
        self.assertTrue(a["admission"]["accepted"])
        self.assertEqual(s.join(30)["state"],"finished")
        self.assertEqual(h.status()["event"]["status"],"completed")
        self.assertEqual(self.count(self.m),3)
        b=h.confirm(r["revision"],approved=True)
        self.assertFalse(b["admission"]["accepted"])
        self.assertEqual(self.count(self.m),3)

    def test_admitted_start_failure_retry_no_second_event(self):
        e,s=self.bind();self.workers(self.m)
        h=GerenteHost(s,self.factory,pedido(),self.m,approved=True);r=h.review()
        with patch.object(s,"start",side_effect=OSError("falha de teste")):
            a=h.confirm(r["revision"],approved=True)
        self.assertTrue(a["admission"]["accepted"] and a["start_error"])
        self.assertEqual(a["event"]["event"]["state"],"queued")
        b=h.confirm(r["revision"],approved=True)
        self.assertFalse(b["admission"]["accepted"])
        self.assertEqual(s.join(30)["state"],"finished")
        self.assertEqual(len(e.report("r")["events"]),1)

    def test_revocation_is_observable_no_start(self):
        e,s=self.bind()
        h=GerenteHost(s,self.factory,pedido(),self.m,approved=True);r=h.review()
        e.revoke("r",approved=True)
        with self.assertRaises(PermissionError):h.confirm(r["revision"],approved=True)
        self.assertEqual(s.report()["state"],"configured")
        self.assertEqual(e.report("r")["events"],[])

    def test_binding_frozen_and_service_in_revision(self):
        e,s=self.bind();d=pedido();h=GerenteHost(s,self.factory,d,self.m,approved=True)
        p=h.review();d["titulo"]="alterado";p["pedido"]["titulo"]="externo"
        self.assertEqual(h.review()["pedido"]["titulo"],"Inspecionar a fixture")
        s2=LocalEventService(self.p/"service2.db","outro")
        s2.configure(e,"r",approved=True)
        h2=GerenteHost(s2,self.factory,pedido(),self.m,approved=True)
        with self.assertRaises(PermissionError):h2.confirm(p["revision"],approved=True)
        self.assertEqual(e.report("r")["events"],[])

    def test_finished_empty_service_cannot_admit_orphan(self):
        e,s=self.bind()
        h=GerenteHost(s,self.factory,pedido(),self.m,approved=True);r=h.review()
        s.start(self.factory,approved=True)
        self.assertEqual(s.join(10)["state"],"finished")
        self.assertEqual(h.status()["event"]["status"],"not_admitted")
        with self.assertRaises(PermissionError):h.confirm(r["revision"],approved=True)
        self.assertEqual(e.report("r")["events"],[])

    def test_status_retries_contention_without_resubmitting(self):
        e,s=self.bind();h=GerenteHost(s,self.factory,pedido(),self.m,approved=True)
        busy=sqlite3.OperationalError("database is locked")
        busy.sqlite_errorcode=sqlite3.SQLITE_BUSY
        expected=h.status()
        with patch.object(h,"_status_once",side_effect=[busy,busy,expected]) as status:
            self.assertEqual(h.status(),expected)
            self.assertEqual(status.call_count,3)
        self.assertEqual(e.report("r")["events"],[])
        with patch.object(h,"_status_once",side_effect=sqlite3.OperationalError("invalid schema")) as status:
            with self.assertRaises(sqlite3.OperationalError):h.status()
            self.assertEqual(status.call_count,1)

    def test_portfolio_waits_for_transient_sqlite_writer_not_lease(self):
        import threading
        import time
        e,s=self.bind()
        ready=threading.Event()
        def hold():
            db=sqlite3.connect(self.p/"port.db",timeout=2)
            try:
                db.execute("BEGIN IMMEDIATE")
                ready.set()
                time.sleep(0.12)
                db.commit()
            finally:db.close()
        t=threading.Thread(target=hold);t.start()
        try:
            self.assertTrue(ready.wait(2))
            h=GerenteHost(s,self.factory,pedido(),self.m,approved=True)
            self.assertEqual(h.status()["event"]["status"],"not_admitted")
            self.assertEqual(e.report("r")["events"],[])
        finally:t.join(3)
