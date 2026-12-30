import copy,json,sqlite3,tempfile,unittest
from pathlib import Path
from impeto.core import Impeto,LeaseBusy
from impeto.portfolio import Portfolio,key_for
from impeto.ipc import LocalWorker
from impeto.experience import ExperienceBook
from impeto.protocolo import canonical
from impeto.wire import proposal_response
ROOT=Path(__file__).resolve().parents[1];PEERS=ROOT.parent
class D8(unittest.TestCase):
    def setUp(self):
        t=tempfile.TemporaryDirectory();self.addCleanup(t.cleanup);self.p=Path(t.name)
        self.root=self.p/"root";self.root.mkdir()
        for n,s in [("a.txt","one"),("b.txt","one\ntwo"),("c.txt","one\ntwo\nthree"),("d.txt","nothing")]:
            (self.root/n).write_text(s)
        self.m=json.loads((ROOT/"exemplos/mission.json").read_text())
        self.m["allowed_capabilities"]=["files.list","files.text_stats","files.line_count"]
        self.m["criteria"]=[{"predicate_id":"files.list.contains_any","arguments":{"min_count":1}},
          {"predicate_id":"files.text_stats.at_least","arguments":{"path":"c.txt","min_words":3,"min_lines":3}},
          {"predicate_id":"files.line_count.at_least","arguments":{"path":"c.txt","min_lines":3}}]
        self.m["budget"]["max_tasks"]=5
        self.i=Impeto(self.p/"i.db");self.addCleanup(self.i.close)
        self.port=Portfolio(self.p/"port.db",self.i);self.addCleanup(lambda:self.port.close())
        self.cache={}
    def workers(self,m):
        key=key_for(m)
        if key in self.cache:return self.cache[key]
        econf=self.p/f"e-{key}.json";xconf=self.p/f"x-{key}.json";edb=self.p/f"e-{key}.db"
        econf.write_text(canonical({"mission":m,"db":str(edb),"root":str(self.root)}))
        e=LocalWorker("executor",PEERS/"EXECUTOR-UNIVERSAL/programa",econf,m)
        xconf.write_text(canonical({"mission":m,"db":str(self.p/f"x-{key}.db"),"catalog":e.catalog()}))
        x=LocalWorker("exegese",PEERS/"EXEGESE/programa",xconf,m)
        self.cache[key]=(x,e,edb);return x,e,edb
    def services(self,m):
        x,e,_=self.workers(m);return x.translate,e.execute,e.lookup
    def count(self,m):
        _,_,db=self.workers(m)
        with sqlite3.connect(db) as c:return c.execute("SELECT count(*) FROM receipts").fetchone()[0]
    def other(self):
        m=copy.deepcopy(self.m);m["mission_id"]="second";m["scope"]["project_id"]="other";return m
    def test_weighted_budget_actual_and_resume(self):
        other=self.other()
        self.port.register("p",[self.m,other],approved=True,policy={"max_steps":4,"weights":[1,3]})
        r=self.port.run("p",self.services,approved=True,max_ticks=2)
        self.assertEqual((r["budget"]["reserved_steps"],self.count(self.m),self.count(other)),(2,0,2))
        self.port.close();self.port=Portfolio(self.p/"port.db",self.i)
        r=self.port.run("p",self.services,approved=True,resume=True)
        self.assertEqual((r["status"],r["budget"]["reserved_steps"],r["budget"]["remaining_steps"],self.count(self.m),self.count(other)),("paused",4,0,1,3))
        rr=self.port.run("p",self.services,approved=True,resume=True)
        self.assertEqual(rr["ticks"],4)
    def test_quantum_clamped(self):
        self.port.register("p",[self.m],approved=True,policy={"max_steps":2,"weights":[1]})
        r=self.port.run("p",self.services,approved=True,quantum=8)
        self.assertEqual((r["budget"]["reserved_steps"],self.count(self.m)),(2,2))
    def test_reservation_before_callback_crash_and_recovery(self):
        self.port.register("p",[self.m],approved=True,policy={"max_steps":3,"weights":[1]})
        def fail(m):
            self.assertEqual(self.port.report("p")["budget"]["reserved_steps"],1)
            peer=Portfolio(self.p/"port.db",self.i)
            try:
                with self.assertRaises(LeaseBusy):peer.run("p",self.services,approved=True,resume=True)
            finally:peer.close()
            raise RuntimeError("interrupção de laboratório")
        with self.assertRaises(RuntimeError):self.port.run("p",fail,approved=True)
        r=self.port.report("p");rid=r["budget"]["inflight"]["id"]
        with self.assertRaises(LeaseBusy):self.port.run("p",self.services,approved=True,resume=True)
        with self.assertRaises(PermissionError):self.port.recover_budget("p",rid)
        self.port.recover_budget("p",rid,confirmed_stopped=True)
        r=self.port.run("p",self.services,approved=True,resume=True)
        self.assertEqual((r["budget"]["reserved_steps"],r["budget"]["inflight"],self.count(self.m)),(3,None,2))
    def test_policy_is_immutable_and_invalid(self):
        with self.assertRaises(ValueError):self.port.register("p",[self.m],approved=True,policy={"max_steps":True,"weights":[1]})
        self.port.register("p",[self.m],approved=True,policy={"max_steps":2,"weights":[1]})
        with self.assertRaises(PermissionError):self.port.register("p",[self.m],approved=True,policy={"max_steps":3,"weights":[1]})
        self.port.register("p",[self.m],approved=True)
        self.assertEqual(self.port.report("p")["budget"]["max_steps"],2)
    def test_unavailable_consumes_reservation_and_continues(self):
        other=self.other();self.port.register("p",[self.m,other],approved=True,policy={"max_steps":4,"weights":[1,1]})
        def services(m):
            if m["mission_id"]==self.m["mission_id"]:raise ConnectionError("offline")
            return self.services(m)
        r=self.port.run("p",services,approved=True)
        self.assertEqual((r["budget"]["reserved_steps"],self.count(other),r["missions"][0]["deferred"]),(4,3,"serviço temporariamente indisponível"))
    def test_objective_worker_gate_and_aggregate(self):
        x,e,_=self.workers(self.m)
        cs=x.preview_objective(self.m,list_first=True)
        self.assertEqual(self.count(self.m),0)
        with self.assertRaises(PermissionError):self.i.register_proposal(self.m,cs)
        self.i.register_proposal(self.m,cs,approved=True)
        r=self.i.run(self.m,x.translate,e.execute,lookup=e.lookup)
        self.assertEqual((r["status"],self.count(self.m)),("completed",3))
        row=self.i.db.execute("SELECT evidence FROM journal WHERE mission=? AND task='task-002'",(key_for(self.m),)).fetchone()
        self.assertEqual(json.loads(row[0])["words"],3)
    def test_aggregate_criterion_both_thresholds(self):
        self.m["criteria"][1]["arguments"]["min_words"]=4
        x,e,_=self.workers(self.m)
        self.assertEqual(self.i.run(self.m,x.translate,e.execute,lookup=e.lookup)["status"],"closed_incomplete")
    def test_portfolio_experience_provider_remaining(self):
        m=copy.deepcopy(self.m);m["criteria"]=[{"predicate_id":"files.locate_lines","arguments":{"min_lines":3,"max_candidates":4,"wave_size":1}}]
        self.port.register("p",[m],approved=True,policy={"max_steps":5,"weights":[1]})
        b=ExperienceBook(self.p/"experience.db");self.addCleanup(b.close);seen=[]
        def provider(req):
            seen.append(req["candidates"]);return proposal_response(req,["c.txt","b.txt","d.txt"])
        r=self.port.run("p",self.services,approved=True,replan_for=b.portfolio_replanner(self.i,provider))
        b.capture(self.i,m)
        self.assertEqual((r["status"],self.count(m),seen,r["budget"]["reserved_steps"]),("completed",3,[["b.txt","c.txt","d.txt"]],3))
        self.assertEqual(b.stats(m,["a.txt","c.txt"]),{"a.txt":(1,0),"c.txt":(1,1)})
