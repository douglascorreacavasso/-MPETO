import copy,threading,time,unittest
from impeto.core import Impeto,LeaseBusy
from impeto.portfolio import Portfolio
from impeto.events import EventSupervisor
from impeto.local_service import LocalEventService
import test_integracao_d11 as prior

class D12(unittest.TestCase):
    setUp=prior.D11.setUp
    workers=prior.D11.workers
    services=prior.D11.services
    count=prior.D11.count
    register=prior.D11.register
    policy=prior.D11.policy
    arm=prior.D11.arm
    signal=prior.D11.signal
    def service(self,*,max_polls=10,interval_ms=10,tick_limit=3,signal=True):
        e=self.register(steps=3);self.arm(e,tick_limit=tick_limit,max_events=1)
        if signal:self.signal(e)
        s=LocalEventService(self.p/"service.db","s")
        s.configure(e,"r",max_polls=max_polls,interval_ms=interval_ms,approved=True)
        self.addCleanup(lambda:s.join(20));return e,s
    def factory(self,services=None):
        i=Impeto(self.p/"i.db");p=Portfolio(self.p/"port.db",i)
        return EventSupervisor(p),services or self.services,lambda:(p.close(),i.close())
    def test_background_completes_using_real_workers(self):
        e,s=self.service();self.workers(self.m)
        s.start(self.factory,approved=True);r=s.join(20)
        self.assertEqual((r["state"],r["polls"],r["reason"],self.count(self.m)),("finished",3,"portfolio_terminal",3))
        self.assertEqual(e.report("r")["portfolio"]["status"],"completed")
        with self.assertRaises(PermissionError):s.start(self.factory,approved=True,resume=True)
    def test_idle_limit_no_dispatch_or_refund(self):
        _,s=self.service(max_polls=3,signal=False)
        def factory():return self.factory(lambda m:self.fail("sem sinal"))
        s.start(factory,approved=True)
        r=s.join(10);self.assertEqual((r["state"],r["polls"],r["reason"]),("finished",3,"poll_limit"))
    def test_stop_and_resume_preserves_budget(self):
        _,s=self.service(interval_ms=50)
        self.workers(self.m);entered=threading.Event();release=threading.Event()
        def control(m):
            entered.set()
            if not release.wait(10):raise RuntimeError("teste sem liberação")
            return self.services(m)
        s.start(lambda:self.factory(control),approved=True)
        try:
            self.assertTrue(entered.wait(10));peer=LocalEventService(self.p/"service.db","s")
            with self.assertRaises(LeaseBusy):peer.start(self.factory,approved=True)
            with self.assertRaises(LeaseBusy):s.recover(approved=True,confirmed_stopped=True)
            peer.stop(approved=True)
        finally:release.set()
        r=s.join(20);self.assertEqual((r["state"],r["polls"],self.count(self.m)),("stopped",1,1))
        with self.assertRaises(PermissionError):s.start(self.factory,approved=True)
        s.start(self.factory,approved=True,resume=True);r=s.join(20)
        self.assertEqual((r["state"],r["polls"],self.count(self.m)),("finished",3,3))
    def test_fault_requires_budget_recovery(self):
        e,s=self.service();self.workers(self.m)
        def fail(m):raise RuntimeError("falha injetada")
        s.start(lambda:self.factory(fail),approved=True);r=s.join(10)
        self.assertEqual((r["state"],r["polls"]),("faulted",1))
        rid=e.report("r")["portfolio"]["budget"]["inflight"]["id"]
        s.start(self.factory,approved=True,resume=True);r=s.join(10)
        self.assertEqual((r["state"],r["reason"],r["polls"]),("faulted","recovery_required",1))
        self.port.recover_budget("p",rid,confirmed_stopped=True)
        s.start(self.factory,approved=True,resume=True);r=s.join(20)
        self.assertEqual((r["state"],r["polls"],self.count(self.m)),("finished",3,2))
    def test_configuration_and_recovery_confirmation(self):
        e,s=self.service(signal=False,max_polls=2)
        with self.assertRaises(PermissionError):s.start(self.factory)
        with self.assertRaises(PermissionError):s.configure(e,"r",max_polls=4,approved=True)
        with s._db() as db:db.execute("UPDATE local_services SET state='running',owner='stale',polls=1 WHERE id='s'")
        with self.assertRaises(PermissionError):s.recover(approved=True)
        with self.assertRaises(LeaseBusy):s.start(self.factory,approved=True,resume=True)
        self.assertEqual(s.recover(approved=True,confirmed_stopped=True)["state"],"interrupted")
        s.start(self.factory,approved=True,resume=True);self.assertEqual(s.join(10)["polls"],2)
    def test_revoked_rule_finishes_without_dispatch(self):
        e,s=self.service(signal=False);e.revoke("r",approved=True)
        s.start(lambda:self.factory(lambda m:self.fail("revogado")),approved=True)
        r=s.join(10);self.assertEqual((r["state"],r["reason"],r["polls"]),("finished","rule_revoked",0))
    def test_fresh_reference_real_workers_and_selection(self):
        self.m["criteria"]=self.m["criteria"][:1]
        (self.root/"report-A.txt").write_text("a");(self.root/"report-B.txt").write_text("b")
        x,e,_=self.workers(self.m);self.i.run(self.m,x.translate,e.execute,lookup=e.lookup)
        fresh=copy.deepcopy(self.m);fresh["mission_id"]="fresh"
        y,f,_=self.workers(fresh)
        q={"mode":"prefix","value":"report"}
        with self.assertRaises(PermissionError):y.revalidate_reference(self.m,"task-001",fresh,"task-001",self.i,q)
        (self.root/"report-A.txt").unlink()
        self.i.run(fresh,y.translate,f.execute,lookup=f.lookup)
        ref=lambda **kw:y.revalidate_reference(self.m,"task-001",fresh,"task-001",self.i,q,**kw)
        self.assertEqual(ref()["status"],"clarification_required")
        self.assertEqual((ref(selected="report-A.txt")["status"],ref(selected="report-B.txt")["status"]),("missing","confirmed"))
        self.assertEqual((self.count(self.m),self.count(fresh)),(1,1))
        with self.assertRaises(PermissionError):ref(selected="a.txt")
        with self.assertRaises(PermissionError):x.revalidate_reference(self.m,"task-001",self.m,"task-001",self.i,q)
