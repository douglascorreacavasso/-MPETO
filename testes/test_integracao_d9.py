import copy, unittest, sqlite3
from impeto.portfolio import Portfolio,key_for
from impeto.core import LeaseBusy
import test_integracao_d8 as prior

class D9(unittest.TestCase):
    setUp=prior.D8.setUp
    workers=prior.D8.workers
    services=prior.D8.services
    count=prior.D8.count
    other=prior.D8.other

    def register(self,ms,**extra):
        self.port.register("p",ms,approved=True,policy={"max_steps":10,"weights":[1]*len(ms),**extra})

    def test_deadline_prefers_least_slack_and_persists(self):
        other=self.other()
        self.register([self.m,other],deadline_seconds=[120,20],seconds_per_task=5)
        r=self.port.run("p",self.services,approved=True,max_ticks=1)
        self.assertEqual((self.count(self.m),self.count(other)),(0,1))
        self.assertEqual(r["supervision"]["missions"][1]["remaining_tasks_estimate"],2)
        before=self.port.db.execute("SELECT started_at FROM supervision WHERE portfolio='p'").fetchone()[0]
        self.port.close();self.port=Portfolio(self.p/"port.db",self.i)
        r=self.port.run("p",self.services,approved=True,resume=True,max_ticks=1)
        self.assertEqual((self.count(self.m),self.count(other)),(0,2))
        self.assertEqual(self.port.db.execute("SELECT started_at FROM supervision WHERE portfolio='p'").fetchone()[0],before)

    def test_invalid_schedule_immutable(self):
        for bad in [[],[True],[0],[604801]]:
            with self.assertRaises(ValueError):self.register([self.m],deadline_seconds=bad,seconds_per_task=2)
        self.register([self.m],deadline_seconds=[20],seconds_per_task=3)
        with self.assertRaises(PermissionError):self.register([self.m],deadline_seconds=[21],seconds_per_task=3)

    def test_cancel_before_start_durable_zero_dispatch(self):
        other=self.other();self.register([self.m,other])
        with self.assertRaises(PermissionError):self.port.cancel("p")
        r=self.port.cancel("p",approved=True)
        self.assertEqual(r["status"],"cancelled")
        self.port.close();self.port=Portfolio(self.p/"port.db",self.i)
        r=self.port.run("p",lambda m:self.fail("não deve chamar serviço"),approved=True,resume=True)
        self.assertEqual((r["status"],r["budget"]["reserved_steps"],r["supervision"]["cancel_requested"]),("cancelled",0,True))

    def test_cancel_after_reservation_before_dispatch(self):
        self.register([self.m])
        def svc(m):
            r=self.port.cancel("p",approved=True)
            self.assertEqual(r["status"],"paused")  # reserva ainda pendente
            return self.services(m)
        r=self.port.run("p",svc,approved=True)
        self.assertEqual((r["status"],self.count(self.m),r["budget"]["reserved_steps"],r["budget"]["inflight"]),("cancelled",0,1,None))

    def test_cancel_during_dispatched_action_preserves_receipt(self):
        other=self.other();self.register([self.m,other])
        def svc(m):
            x,e,_=self.workers(m)
            def execute(c):
                r=self.port.cancel("p",approved=True)
                self.assertTrue(r["supervision"]["cancellation_pending"])
                return e.execute(c)
            return x.translate,execute,e.lookup
        r=self.port.run("p",svc,approved=True,quantum=1)
        self.assertEqual((r["status"],self.count(self.m),self.count(other)),("cancelled",1,0))
        self.assertEqual([t["state"] for t in r["missions"][0]["report"]["tasks"]],["succeeded","cancelled","cancelled"])

    def test_cancel_recovery_inflight_no_refund(self):
        self.register([self.m])
        def broken(m):raise RuntimeError("falha simulada")
        with self.assertRaises(RuntimeError):self.port.run("p",broken,approved=True)
        r=self.port.cancel("p",approved=True)
        self.assertEqual(r["status"],"paused")
        self.port.recover_budget("p",r["budget"]["inflight"]["id"],confirmed_stopped=True)
        r=self.port.reconcile_cancel("p")
        self.assertEqual((r["status"],r["budget"]["reserved_steps"],self.count(self.m)),("cancelled",1,0))

    def test_expired_owner_requires_confirmation_and_dispatch_uncertain(self):
        self.register([self.m]);key=key_for(self.m)
        with self.i.db:
            self.i.db.execute("UPDATE controls SET owner='old',expires=1 WHERE mission=?",(key,))
            self.i.db.execute("UPDATE tasks SET state='dispatching' WHERE mission=? AND id='task-001'",(key,))
        r=self.port.cancel("p",approved=True)
        self.assertTrue(r["supervision"]["cancellation_pending"])
        r=self.port.reconcile_cancel("p",confirmed_stopped=True)
        self.assertEqual((r["status"],r["missions"][0]["report"]["tasks"][0]["state"]),("cancelled","uncertain"))

    def test_worker_clarifies_without_receipt_or_plan(self):
        m=copy.deepcopy(self.m);del m["criteria"][1]["arguments"]["min_lines"]
        x,e,_=self.workers(m)
        d=x.diagnose_objective(m,list_first=True)
        self.assertEqual(d,{"ready":False,"issues":[{"criterion_index":2,"code":"missing_fields","fields":["min_lines"]}]})
        self.assertEqual(self.count(m),0)
        with self.assertRaises(ValueError):x.preview_objective(m,list_first=True)
        good=self.m;good["mission_id"]="clarified"
        x,e,_=self.workers(good)
        self.assertTrue(x.diagnose_objective(good,list_first=True)["ready"])
        self.i.register_proposal(good,x.preview_objective(good,list_first=True),approved=True)
        self.assertEqual(self.i.run(good,x.translate,e.execute,lookup=e.lookup)["status"],"completed")
        self.assertEqual(self.count(good),3)
