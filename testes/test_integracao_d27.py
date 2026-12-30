"""Contrato de configuração D27 e continuidade no serviço D12."""
import copy
import json
import unittest
from impeto.cain import CainProvider
from impeto.gerente import GerenteHost,SOURCE,EVENT_TYPE
from impeto.local_service import LocalEventService
from impeto.events import EventSupervisor
from impeto.portfolio import Portfolio,key_for
from impeto.core import Impeto
from impeto.wire import proposal_request,proposal_response
from test_integracao_d25 import pedido
import test_integracao_d7 as prior
from unittest.mock import patch

class D27(unittest.TestCase):
    setUp=prior.D7.setUp
    workers=prior.D7.workers
    services=prior.D7.services
    counts=prior.D7.counts
    search=prior.D7.search
    CONFIG={"port":27425,"instance":"a"*32,"model":"local-test","timeout":2}
    def bind(self,m=None,cain=None):
        m=m or self.search()
        self.port.register("p",[m],approved=True,policy={"max_steps":5,"weights":[1]})
        broker=EventSupervisor(self.port)
        broker.arm("r","p",{"mode":"signal","source":SOURCE,"event_type":EVENT_TYPE,"max_events":1,
                             "tick_limit":5,"quantum":1,"chunk_ticks":1},approved=True)
        service=LocalEventService(self.p/"service.db","s")
        service.configure(broker,"r",approved=True,interval_ms=10,max_polls=10,cain=cain)
        self.addCleanup(lambda:service.join(30))
        return broker,service,m
    def factory(self):
        i=Impeto(self.p/"i.db");p=Portfolio(self.p/"port.db",i)
        return EventSupervisor(p),self.services,lambda:(p.close(),i.close())
    def test_explicit_config_bound_to_review_and_no_network_before_signal(self):
        c=copy.deepcopy(self.CONFIG)
        with patch.object(CainProvider,"_call",side_effect=AssertionError("rede antes de admissão")):
            b,s,m=self.bind(cain=c)
            c["port"]=28
            h=GerenteHost(s,self.factory,pedido(),m,approved=True)
            self.assertEqual(h.review()["service_config"]["cain"],self.CONFIG)
            self.assertEqual(s.report()["state"],"configured")
            self.assertEqual(b.report("r")["events"],[])
            with self.assertRaises(PermissionError):
                s.configure(b,"r",approved=True,interval_ms=10,max_polls=10,cain=c)
            with self.assertRaises(PermissionError):
                s.configure(b,"r",interval_ms=10,max_polls=10,cain=self.CONFIG)
            self.assertEqual(h.status()["event"]["status"],"not_admitted")
    def test_invalid_configs_and_static_not_proposed(self):
        for bad in [{**self.CONFIG,"url":"https://example.invalid"},{**self.CONFIG,"port":True},
                    {**self.CONFIG,"instance":"x"*32},{**self.CONFIG,"timeout":21},
                    {**self.CONFIG,"model":"bad model"},{}]:
            with self.assertRaises(ValueError):CainProvider.from_config(bad)
        p=CainProvider.from_config(self.CONFIG)
        self.assertIsNone(p.replan_for(self.m))
    def test_replan_passes_only_typed_goal_and_remaining_names(self):
        m=self.search();p=CainProvider.from_config(self.CONFIG)
        captured=[]
        def call(method,path,payload=None):
            captured.append((method,path,payload))
            if method=="GET":return {"service":"CAIN_Lab","instance":"a"*32}
            return {"reply":"[1,0,2]"}
        with patch.object(p,"_call",side_effect=call):
            self.assertEqual(p.replan_for(m)(("b.txt","c.txt","d.txt")),["c.txt","b.txt","d.txt"])
        data=captured[1][2]
        self.assertEqual(set(data["context"]),{"goal_sha256","candidates","goal"})
        self.assertEqual(data["context"]["goal"],{"predicate":"files.locate_lines","min_lines":3})
        self.assertEqual(data["context"]["candidates"],[(0,"b.txt"),(1,"c.txt"),(2,"d.txt")])
        self.assertFalse(data["history"])
    def test_service_replans_using_existing_journal_and_finite_budget(self):
        b,s,m=self.bind(cain=self.CONFIG);self.workers(m)
        seen=[]
        def suggestion(provider,req,*,min_lines=None):
            seen.append((req["candidates"],min_lines))
            return proposal_response(req,["c.txt","b.txt","d.txt"])
        with patch.object(CainProvider,"__call__",suggestion):
            h=GerenteHost(s,self.factory,pedido(),m,approved=True)
            h.confirm(h.review()["revision"],approved=True)
            self.assertEqual(s.join(30)["state"],"finished")
        r=self.i.report(key_for(m))
        self.assertEqual(seen,[ (["b.txt","c.txt","d.txt"],3) ])
        self.assertEqual((r["status"],r["discovery"]["found_path"],self.counts(m)),("completed","c.txt",3))
        self.assertEqual(r["discovery"]["replans"][0]["source"],"proposal_accepted")
        self.assertEqual(b.report("r")["portfolio"]["budget"]["reserved_steps"],3)
    def test_invalid_and_unavailable_causes_keep_remaining_order(self):
        b,s,m=self.bind(cain=self.CONFIG);self.workers(m)
        with patch.object(CainProvider,"__call__",side_effect=ConnectionError("offline")):
            h=GerenteHost(s,self.factory,pedido(),m,approved=True)
            h.confirm(h.review()["revision"],approved=True)
            self.assertEqual(s.join(30)["state"],"finished")
        r=self.i.report(key_for(m))
        self.assertEqual((r["status"],r["discovery"]["found_path"],self.counts(m)),("completed","c.txt",4))
        self.assertEqual([x["source"] for x in r["discovery"]["replans"]],["proposal_rejected","proposal_rejected"])
        self.assertEqual(b.report("r")["portfolio"]["budget"]["reserved_steps"],4)
    def test_no_remote_query_if_cancelled_or_only_one_remaining(self):
        for idx,m in enumerate([self.search(),self.search()]):
            m["mission_id"]="d27-"+str(idx)
            if idx==0:
                self.i.register(m);self.i.cancel(key_for(m))
            else:
                m["criteria"][0]["arguments"]["max_candidates"]=2
            x,e,_=self.workers(m)
            provider=CainProvider.from_config(self.CONFIG)
            with patch.object(provider,"_call",side_effect=AssertionError("consulta desnecessária")) as call:
                r=self.i.run(m,x.translate,e.execute,lookup=e.lookup,replanner=provider.replan_for(m))
                self.assertFalse(call.called)
            self.assertEqual(r["status"],"cancelled" if idx==0 else "closed_incomplete")
