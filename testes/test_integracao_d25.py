"""Admissão correlacionada do Gerente, sem montar comandos."""
import copy
import unittest
from impeto.gerente import GerenteHandoff,SOURCE,EVENT_TYPE
from impeto.events import EventSupervisor
from impeto.portfolio import Portfolio
import test_integracao_d11 as prior

def pedido():
    return dict(titulo="Inspecionar a fixture",nome="inspecionar",linguagem="python",
                arquivo="inspecionar.py",o_que_fazer="Conferir a fixture",pronto_quando=["conferida"],
                teste=["provas"],interface=[],texto_do_doug="Conferir a fixture",origem="bancada",
                programa="fora do foco",prioridade=99,sem_modelo=True)

class D25(unittest.TestCase):
    setUp=prior.D11.setUp
    other=prior.D11.other
    register=prior.D11.register
    policy=prior.D11.policy
    arm=prior.D11.arm
    def bind(self,**kw):
        e=self.register();self.arm(e,**{"source":SOURCE,"event_type":EVENT_TYPE,"max_events":1,**kw})
        return e,GerenteHandoff(e,"r")
    def test_review_is_read_only_requires_explicit_approval(self):
        e,h=self.bind();d=pedido()
        before=e.report("r");r=h.review(d,self.m)
        self.assertEqual(before,e.report("r"))
        self.assertEqual(r["pedido"],d)
        self.assertEqual(h.observe(d,self.m,r["revision"])["status"],"not_admitted")
        for invalid in (False,1,None,"sim"):
            with self.assertRaises(PermissionError):h.submit(d,self.m,r["revision"],approved=invalid)
        self.assertEqual(before,e.report("r"))
    def test_replay_and_quota_across_reopen(self):
        e,h=self.bind();d=pedido();r=h.review(d,self.m)
        self.assertTrue(h.submit(d,self.m,r["revision"],approved=True)["accepted"])
        self.port.close();self.port=Portfolio(self.p/"port.db",self.i);h=GerenteHandoff(EventSupervisor(self.port),"r")
        self.assertFalse(h.submit(d,self.m,r["revision"],approved=True)["accepted"])
        self.assertEqual(h.observe(d,self.m,r["revision"])["event"]["state"],"queued")
        changed={**d,"titulo":"Outro"}
        with self.assertRaises(PermissionError):h.submit(changed,self.m,h.review(changed,self.m)["revision"],approved=True)
    def test_changed_pedido_or_mission_denied(self):
        e,h=self.bind();d=pedido();r=h.review(d,self.m)
        for m,x in [(self.m,{**d,"o_que_fazer":"Outro"}),(self.other(),d)]:
            with self.assertRaises(PermissionError):h.submit(x,m,r["revision"],approved=True)
        self.assertEqual(e.report("r")["events"],[])
    def test_revoke_before_dispatch(self):
        e,h=self.bind();d=pedido();r=h.review(d,self.m)
        h.submit(d,self.m,r["revision"],approved=True);e.revoke("r",approved=True)
        with self.assertRaises(PermissionError):h.submit(d,self.m,r["revision"],approved=True)
        self.assertEqual(h.observe(d,self.m,r["revision"])["event"]["state"],"revoked")
        self.assertEqual(e.report("r")["portfolio"]["budget"]["reserved_steps"],0)
    def test_invalid_source_or_quota(self):
        e,h=self.bind(source="other")
        with self.assertRaises(PermissionError):h.review(pedido(),self.m)
        e.revoke("r",approved=True)
        e.arm("multi","p",self.policy(source=SOURCE,event_type=EVENT_TYPE,max_events=2),approved=True)
        with self.assertRaises(PermissionError):GerenteHandoff(e,"multi").review(pedido(),self.m)
    def test_multiple_missions_refused(self):
        self.port.register("p",[self.m,self.other()],approved=True,policy={"max_steps":5,"weights":[1,1]})
        e=EventSupervisor(self.port);self.arm(e,source=SOURCE,event_type=EVENT_TYPE,max_events=1)
        with self.assertRaises(PermissionError):GerenteHandoff(e,"r").review(pedido(),self.m)
    def test_malformed_payload_refused(self):
        e,h=self.bind();d=pedido()
        for x in ({**d,"approved":True},{**d,"prioridade":True},{**d,"teste":[]},{**d,"nome":"../file"},{**d,"titulo":"x"*9000}):
            with self.assertRaises(ValueError):h.review(x,self.m)
        self.assertEqual(e.report("r")["events"],[])
