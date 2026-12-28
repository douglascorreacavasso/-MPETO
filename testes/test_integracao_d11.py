import copy,time,unittest,sqlite3
from impeto.events import EventSupervisor
from impeto.portfolio import Portfolio,key_for
from impeto.core import LeaseBusy
import test_integracao_d8 as prior

class D11(unittest.TestCase):
    setUp=prior.D8.setUp
    workers=prior.D8.workers
    services=prior.D8.services
    count=prior.D8.count
    other=prior.D8.other
    def register(self,steps=5):
        self.port.register("p",[self.m],approved=True,policy={"max_steps":steps,"weights":[1]})
        return EventSupervisor(self.port)
    def policy(self,**extra):
        return {"mode":"signal","source":"trusted-local","event_type":"ready","max_events":2,"tick_limit":2,"quantum":1,"chunk_ticks":1,**extra}
    def arm(self,e,**extra):
        e.arm("r","p",self.policy(**extra),approved=True)
    def signal(self,e,id="ev1"):
        return e.signal("r",id,source="trusted-local",event_type="ready")
    def test_event_dedup_and_retains_budget_across_restart(self):
        e=self.register();self.arm(e)
        self.assertTrue(self.signal(e));self.assertFalse(self.signal(e))
        r=e.poll("r",self.services);aid=r["events"][0]["activation_id"]
        self.assertEqual((r["events"][0]["state"],self.count(self.m)),("running",1))
        self.port.close();self.port=Portfolio(self.p/"port.db",self.i);e=EventSupervisor(self.port)
        r=e.poll("r",self.services)
        self.assertEqual((r["events"][0]["state"],r["events"][0]["activation_id"],self.count(self.m)),("closed",aid,2))
        self.assertGreaterEqual(r["events"][0]["elapsed_seconds"],0)
        self.assertGreaterEqual(r["events"][0]["queue_seconds"],0)
        e.poll("r",lambda m:self.fail("evento duplicado não admite"))
        self.assertTrue(self.signal(e,"ev2"));e.poll("r",self.services)
        self.assertEqual(self.count(self.m),3)
    def test_rule_source_quota_and_immutable(self):
        e=self.register()
        with self.assertRaises(PermissionError):e.arm("r","p",self.policy())
        self.arm(e,max_events=1)
        with self.assertRaises(PermissionError):e.signal("r","ev1",source="other",event_type="ready")
        with self.assertRaises(PermissionError):e.signal("r","ev1",source="trusted-local",event_type="other")
        self.signal(e)
        self.assertFalse(self.signal(e))
        with self.assertRaises(PermissionError):self.signal(e,"ev2")
        with self.assertRaises(PermissionError):self.arm(e,max_events=2)
    def test_clock_not_before_and_one_shot(self):
        e=self.register();common={"mode":"clock","max_events":1,"tick_limit":2,"quantum":1,"chunk_ticks":2}
        e.arm("future","p",{**common,"not_before":int(time.time())+3600},approved=True)
        self.assertEqual(e.poll("future",lambda m:self.fail("ainda não chegou"))["events"],[])
        e.revoke("future",approved=True)
        e.arm("due","p",{**common,"not_before":int(time.time())-1},approved=True)
        r=e.poll("due",self.services)
        self.assertEqual((r["events"][0]["id"],r["events"][0]["state"],self.count(self.m)),("clock-once","closed",2))
        e.poll("due",lambda m:self.fail("relógio não repete"))
        self.assertEqual(len(e.report("due")["events"]),1)
    def test_interruption_event_claim_recovery_no_refund(self):
        e=self.register();self.arm(e);self.signal(e)
        def fail(m):raise RuntimeError("interrupção controlada")
        with self.assertRaises(RuntimeError):e.poll("r",fail)
        r=e.report("r");aid=r["events"][0]["activation_id"]
        self.assertEqual(r["events"][0]["state"],"running")
        with self.assertRaises(LeaseBusy):e.poll("r",self.services)
        self.port.recover_budget("p",r["portfolio"]["budget"]["inflight"]["id"],confirmed_stopped=True)
        r=e.poll("r",self.services)
        self.assertEqual((r["events"][0]["activation_id"],r["events"][0]["state"],self.count(self.m)),(aid,"closed",1))
        self.assertEqual(r["portfolio"]["budget"]["reserved_steps"],2)
    def test_revocation_and_cancellation(self):
        e=self.register();self.arm(e);self.signal(e)
        with self.assertRaises(PermissionError):e.revoke("r")
        r=e.revoke("r",approved=True)
        self.assertEqual(r["events"][0]["state"],"revoked")
        e.poll("r",lambda m:self.fail("revogado"))
        with self.assertRaises(PermissionError):self.signal(e,"ev2")
        self.assertEqual(self.port.report("p")["budget"]["reserved_steps"],0)
    def test_cancel_portfolio_no_event_dispatch(self):
        e=self.register();self.arm(e);self.signal(e)
        self.port.cancel("p",approved=True)
        r=e.poll("r",lambda m:self.fail("cancelado"))
        self.assertEqual((r["events"][0]["state"],r["portfolio"]["status"],r["portfolio"]["budget"]["reserved_steps"]),("closed","cancelled",0))
    def test_reference_real_worker_and_no_extra_receipt(self):
        self.m["criteria"]=self.m["criteria"][:1]
        (self.root/"report-A.txt").write_text("one");(self.root/"report-B.txt").write_text("two")
        x,e,_=self.workers(self.m)
        with self.assertRaises(PermissionError):x.resolve_reference(self.m,self.i,"task-001",{"mode":"prefix","value":"report"})
        r=self.i.run(self.m,x.translate,e.execute,lookup=e.lookup)
        self.assertEqual(r["status"],"completed")
        d=x.resolve_reference(self.m,self.i,"task-001",{"mode":"prefix","value":"report"})
        self.assertEqual((d["status"],d["candidates"],self.count(self.m)),("ambiguous",["report-A.txt","report-B.txt"],1))
        d=x.resolve_reference(self.m,self.i,"task-001",{"mode":"exact","value":"report-A.txt"})
        self.assertEqual((d["status"],d["candidates"]),("unique",["report-A.txt"]))
        other=copy.deepcopy(self.m);other["scope"]["project_id"]="other"
        with self.assertRaises(PermissionError):x.resolve_reference(other,self.i,"task-001",{"mode":"prefix","value":"report"})
        self.assertEqual(self.count(self.m),1)
    def test_reference_journal_tampering_refuses(self):
        self.m["criteria"]=self.m["criteria"][:1]
        x,e,_=self.workers(self.m);self.i.run(self.m,x.translate,e.execute,lookup=e.lookup)
        with self.i.db:self.i.db.execute("UPDATE journal SET evidence=? WHERE mission=? AND task='task-001'",('{"entries":["fake.txt"]}',key_for(self.m)))
        with self.assertRaises(PermissionError):x.resolve_reference(self.m,self.i,"task-001",{"mode":"exact","value":"fake.txt"})

    def test_comparison_event_and_manual_same_budget(self):
        # Ensaio pareado de dois modos; não benchmark nem estatística geral.
        e=self.register(steps=3);self.arm(e,max_events=1,tick_limit=3)
        self.signal(e)
        aid=e.report("r")["events"][0]["activation_id"]
        with self.assertRaises(PermissionError):self.port.activate("p",aid,self.services,approved=True,tick_limit=3)
        for _ in range(3):r=e.poll("r",self.services)
        self.assertEqual((r["portfolio"]["status"],self.count(self.m),r["events"][0]["state"]),("completed",3,"closed"))
        self.assertGreaterEqual(r["events"][0]["elapsed_seconds"],0)
        other=copy.deepcopy(self.m);other["mission_id"]="manual"
        self.port.register("manual",[other],approved=True,policy={"max_steps":3,"weights":[1]})
        for i in range(3):
            r=self.port.activate("manual","manual-a",self.services,approved=True,resume=bool(i),tick_limit=3,chunk_ticks=1)
        self.assertEqual((r["status"],self.count(other),r["activation"]["consumed_ticks"]),("completed",3,3))
