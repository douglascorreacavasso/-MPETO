"""D23: invariantes de admissão/reconciliação. Sem novos efeitos."""
import unittest
from impeto.events import EventSupervisor
from impeto.local_service import LocalEventService
from impeto.core import LeaseBusy
import test_integracao_d11 as prior

class D23(unittest.TestCase):
    setUp=prior.D11.setUp
    workers=prior.D11.workers
    services=prior.D11.services
    count=prior.D11.count
    register=prior.D11.register
    policy=prior.D11.policy
    arm=prior.D11.arm
    signal=prior.D11.signal

    def test_revocation_closes_idle_event_session_and_new_rule_can_continue(self):
        b=self.register();self.arm(b,tick_limit=3);self.signal(b)
        r=b.poll("r",self.services)
        self.assertEqual((r["events"][0]["state"],self.count(self.m)),("running",1))
        r=b.revoke("r",approved=True)
        self.assertEqual((r["events"][0]["state"],r["portfolio"]["status"]),("revoked","paused"))
        self.assertNotIn("active_activation", r["portfolio"])
        self.assertEqual(r["portfolio"]["budget"]["reserved_steps"],1)
        b.arm("next","p",self.policy(tick_limit=3,chunk_ticks=3),approved=True)
        b.signal("next","ev",source="trusted-local",event_type="ready")
        r=b.poll("next",self.services)
        self.assertEqual((r["portfolio"]["status"],self.count(self.m),r["portfolio"]["budget"]["reserved_steps"]),("completed",3,3))

    def test_revocation_during_admitted_tick_never_reserves_next_tick(self):
        b=self.register();self.arm(b,tick_limit=3,chunk_ticks=3);self.signal(b);self.signal(b,"ev2")
        calls=[]
        def services(m):
            calls.append(m["mission_id"])
            if len(calls)==1:
                x=b.revoke("r",approved=True)
                self.assertEqual(x["events"][0]["state"],"running")
                self.assertEqual(x["events"][1]["state"],"revoked")
                self.assertIsNotNone(x["portfolio"]["budget"]["inflight"])
            return self.services(m)
        r=b.poll("r",services)
        self.assertEqual(len(calls),1)
        self.assertEqual((self.count(self.m),r["portfolio"]["budget"]["reserved_steps"]),(1,1))
        self.assertEqual([e["state"] for e in r["events"]],["revoked","revoked"])
        self.assertNotIn("active_activation",r["portfolio"])
        self.assertEqual(b.poll("r",lambda _:self.fail("nova admissão"))["events"],r["events"])

    def test_cancelled_idle_event_is_closed_without_additional_poll(self):
        b=self.register();self.arm(b,tick_limit=3);self.signal(b)
        s=LocalEventService(self.p/"service.db","s")
        s.configure(b,"r",approved=True,max_polls=10)
        r=b.poll("r",self.services)
        self.assertEqual(r["events"][0]["state"],"running")
        self.port.cancel("p",approved=True)
        # Factory same durable banks in its own thread.
        from impeto.core import Impeto
        from impeto.portfolio import Portfolio
        def factory():
            i=Impeto(self.p/"i.db");p=Portfolio(self.p/"port.db",i)
            return EventSupervisor(p),lambda _:self.fail("cancelado"),lambda:(p.close(),i.close())
        s.start(factory,approved=True)
        result=s.join(15)
        self.assertEqual((result["state"],result["polls"]),("finished",0))
        r=b.report("r")
        self.assertEqual((r["events"][0]["state"],r["events"][0]["reason"]),("closed","cancelled"))
        self.assertNotIn("active_activation",r["portfolio"])
        self.assertEqual((r["portfolio"]["budget"]["reserved_steps"],self.count(self.m)),(1,1))

    def test_inflight_revoked_event_remains_open_until_recovery(self):
        b=self.register();self.arm(b,tick_limit=3);self.signal(b)
        def crash(_):raise RuntimeError("interrupção controlada antes de executar")
        with self.assertRaises(RuntimeError):b.poll("r",crash)
        r=b.revoke("r",approved=True)
        rid=r["portfolio"]["budget"]["inflight"]["id"]
        self.assertEqual(r["events"][0]["state"],"running")
        self.assertIn("active_activation",r["portfolio"])
        with self.assertRaises(PermissionError):self.port.recover_budget("p",rid)
        self.port.recover_budget("p",rid,confirmed_stopped=True)
        r=b.poll("r",lambda _:self.fail("revogado"))
        self.assertEqual((r["events"][0]["state"],r["portfolio"]["budget"]["reserved_steps"]),("revoked",1))
        self.assertNotIn("active_activation",r["portfolio"])
        self.assertEqual(self.count(self.m),0)

    def test_revoking_queued_event_never_closes_unrelated_manual_activation(self):
        b=self.register();self.arm(b,tick_limit=3);self.signal(b)
        rr=self.port.activate("p","manual",self.services,approved=True,tick_limit=3,chunk_ticks=1)
        self.assertEqual(rr["activation"]["state"],"open")
        r=b.revoke("r",approved=True)
        self.assertEqual(r["portfolio"]["active_activation"]["id"],"manual")
        self.assertEqual(r["events"][0]["state"],"revoked")
        self.assertEqual(r["portfolio"]["budget"]["reserved_steps"],1)

    def test_revocation_after_activation_creation_before_initial_reservation(self):
        from unittest.mock import patch
        from impeto import budget
        b=self.register();self.arm(b,tick_limit=3);self.signal(b)
        run=budget.run
        def revoke_first(*a,**kw):
            r=b.revoke("r",approved=True)
            self.assertEqual(r["events"][0]["state"],"revoked")
            return run(*a,**kw)
        with patch.object(budget,"run",side_effect=revoke_first):
            r=b.poll("r",lambda _:self.fail("não houve reserva"))
        self.assertEqual((r["events"][0]["state"],r["portfolio"]["budget"]["reserved_steps"]),("revoked",0))
        self.assertNotIn("active_activation",r["portfolio"])

    def test_last_reservation_inflight_is_not_closed_as_exhaustion(self):
        b=self.register(steps=1);self.arm(b,tick_limit=1);self.signal(b)
        def fail(_):raise RuntimeError("interrupção")
        with self.assertRaises(RuntimeError):b.poll("r",fail)
        with self.assertRaises(LeaseBusy):b.poll("r",lambda _:self.fail("reserva pendente"))
        r=b.report("r")
        self.assertTrue(r["portfolio"]["budget"]["exhausted"])
        self.assertIsNotNone(r["portfolio"]["budget"]["inflight"])
        self.assertEqual(r["events"][0]["state"],"running")
