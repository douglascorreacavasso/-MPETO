import copy,json,sqlite3,tempfile,unittest
from pathlib import Path
from impeto.core import Impeto,plan
from impeto.portfolio import Portfolio,key_for
from impeto.ipc import LocalWorker
from impeto.experience import ExperienceBook
from impeto.protocolo import canonical
from impeto.wire import proposal_response
ROOT=Path(__file__).resolve().parents[1];PEERS=ROOT.parent
class D7(unittest.TestCase):
    def setUp(self):
        t=tempfile.TemporaryDirectory();self.addCleanup(t.cleanup);self.p=Path(t.name)
        self.root=self.p/"root";self.root.mkdir()
        for n,s in [("a.txt","one"),("b.txt","one\ntwo"),("c.txt","one\ntwo\nthree"),("d.txt","nothing")]:
            (self.root/n).write_text(s)
        self.m=json.loads((ROOT/"exemplos/mission.json").read_text())
        self.m["allowed_capabilities"]=["files.list","files.word_count","files.line_count"]
        self.m["criteria"]=[{"predicate_id":"files.list.contains_any","arguments":{"min_count":1}},
          {"predicate_id":"files.word_count.at_least","arguments":{"path":"c.txt","min_words":3}},
          {"predicate_id":"files.line_count.at_least","arguments":{"path":"c.txt","min_lines":3}}]
        self.m["budget"]["max_tasks"]=5
        self.i=Impeto(self.p/"i.db");self.addCleanup(lambda:self.i.close())
        self.port=Portfolio(self.p/"port.db",self.i);self.addCleanup(lambda:self.port.close())
        self.b=ExperienceBook(self.p/"experience.db");self.addCleanup(self.b.close)
        self.cache={}
    def workers(self,m):
        key=key_for(m)
        if key in self.cache:return self.cache[key]
        econf=self.p/f"e-{key}.json";xconf=self.p/f"x-{key}.json";edb=self.p/f"e-{key}.db"
        econf.write_text(canonical({"mission":m,"db":str(edb),"root":str(self.root)}))
        e=LocalWorker("executor",PEERS/"EXECUTOR-UNIVERSAL/programa",econf,m)
        xconf.write_text(canonical({"mission":m,"db":str(self.p/f"x-{key}.db"),"catalog":e.catalog()}))
        x=LocalWorker("exegese",PEERS/"EXEGESE/programa",xconf,m)
        self.cache[key]=(x,e,edb)
        return x,e,edb
    def services(self,m):
        x,e,_=self.workers(m);return x.translate,e.execute,e.lookup
    def counts(self,m):
        _,_,db=self.workers(m)
        with sqlite3.connect(db) as con:return con.execute("SELECT count(*) FROM receipts").fetchone()[0]
    def steps(self):
        return [{"task_id":t["id"],"instruction":t["instruction"],"depends_on":[] if t["id"]=="task-001" else ["task-001"]} for t in plan(self.m)]
    def test_dag_approval_and_actual_execution(self):
        x,e,_=self.workers(self.m)
        cs=x.preview_dag(self.m,self.steps())
        self.assertEqual(self.counts(self.m),0)
        with self.assertRaises(PermissionError):self.i.register_proposal(self.m,cs)
        key=self.i.register_proposal(self.m,cs,approved=True)
        r=self.i.run(self.m,x.translate,e.execute,lookup=e.lookup)
        self.assertEqual((r["status"],self.counts(self.m)),("completed",3))
        self.assertEqual(self.i.report(key)["status"],"completed")
    def test_dag_gate_rejects_other_criteria(self):
        x,_,_=self.workers(self.m);steps=self.steps();steps[1]["instruction"]="contar palavras de a.txt"
        cs=x.preview_dag(self.m,steps)
        with self.assertRaises(PermissionError):self.i.register_proposal(self.m,cs,approved=True)
        self.assertEqual(self.counts(self.m),0)
    def test_two_missions_round_robin_resume(self):
        m=copy.deepcopy(self.m);m["mission_id"]="second";m["scope"]["project_id"]="other"
        self.port.register("portfolio",[self.m,m],approved=True)
        r=self.port.run("portfolio",self.services,approved=True,max_ticks=2)
        self.assertEqual((r["status"],r["ticks"],[self.counts(s) for s in [self.m,m]]),("paused",2,[1,1]))
        self.port.close();self.port=Portfolio(self.p/"port.db",self.i)
        with self.assertRaises(PermissionError):self.port.run("portfolio",self.services,approved=True)
        r=self.port.run("portfolio",self.services,approved=True,resume=True)
        self.assertEqual((r["status"],r["ticks"],[self.counts(s) for s in [self.m,m]]),("completed",6,[3,3]))
    def test_incomplete_mission_does_not_block_other(self):
        m=copy.deepcopy(self.m);m["mission_id"]="impossible";m["criteria"][1]["arguments"]["min_words"]=999
        self.port.register("p",[self.m,m],approved=True)
        r=self.port.run("p",self.services,approved=True)
        self.assertEqual((r["status"],[x["report"]["status"] for x in r["missions"]]),("closed_incomplete",["completed","closed_incomplete"]))
    def test_immutable_and_no_approval(self):
        with self.assertRaises(PermissionError):self.port.register("p",[self.m])
        with self.assertRaises(ValueError):self.port.register("p",[self.m,self.m],approved=True)
        self.port.register("p",[self.m],approved=True)
        m=copy.deepcopy(self.m);m["objective"]="outro"
        with self.assertRaises(PermissionError):self.port.register("p",[m],approved=True)
        with self.assertRaises(PermissionError):self.port.run("p",self.services)
        self.assertEqual(self.counts(self.m),0)
    def search(self):
        m=copy.deepcopy(self.m);m["criteria"]=[{"predicate_id":"files.locate_lines","arguments":{"min_lines":3,"max_candidates":4,"wave_size":1}}]
        return m
    def test_replanner_only_remaining_and_actual_receipts(self):
        m=self.search();x,e,_=self.workers(m);seen=[]
        def suggest(req):
            seen.append(req["candidates"])
            return proposal_response(req,["c.txt","b.txt","d.txt"])
        r=self.b.run(self.i,m,x.translate,e.execute,lookup=e.lookup,replan_provider=suggest)
        self.assertEqual(seen,[["b.txt","c.txt","d.txt"]])
        self.assertEqual((r["status"],r["discovery"]["found_path"],self.counts(m)),("completed","c.txt",3))
        self.assertEqual((r["discovery"]["replans"][0]["source"],r["experience"]["feedback_added"]),("proposal_accepted",2))
        # Opcional por missão, também via carteira; mesma validação da cauda.
        m2=copy.deepcopy(m);m2["mission_id"]="replan-portfolio"
        self.port.register("rp",[m2],approved=True)
        def replan_factory(s):
            self.assertEqual(key_for(s),key_for(m2))
            return lambda names: sorted(names,key=lambda n:(n!="c.txt",n))
        rr=self.port.run("rp",self.services,approved=True,replan_for=replan_factory)
        self.assertEqual((rr["status"],self.counts(m2),rr["missions"][0]["report"]["discovery"]["found_path"]),("completed",3,"c.txt"))
    def test_invalid_replanner_keeps_prior_order(self):
        m=self.search();x,e,_=self.workers(m)
        def bad(req):return proposal_response(req,["outside.txt"]*len(req["candidates"]))
        r=self.b.run(self.i,m,x.translate,e.execute,lookup=e.lookup,replan_provider=bad)
        self.assertEqual((r["status"],self.counts(m),r["discovery"]["found_path"]),("completed",4,"c.txt"))
        self.assertTrue(all(s["source"]=="proposal_rejected" for s in r["discovery"]["replans"]))
    def test_word_criterion_negative(self):
        self.m["criteria"][1]["arguments"]["min_words"]=999
        x,e,_=self.workers(self.m)
        r=self.i.run(self.m,x.translate,e.execute,lookup=e.lookup)
        self.assertEqual((r["status"],r["tasks"][1]["state"]),("closed_incomplete","failed"))

    def test_unavailable_service_deferred_once(self):
        m=copy.deepcopy(self.m);m["mission_id"]="later"
        self.port.register("p",[m,self.m],approved=True)
        calls=[]
        def unavailable(s):
            if s["mission_id"]=="later":
                calls.append(s["mission_id"]);raise ConnectionError("offline")
            return self.services(s)
        r=self.port.run("p",unavailable,approved=True)
        self.assertEqual((r["status"],calls,r["missions"][1]["report"]["status"]),("paused",["later"],"completed"))
        self.assertIsNotNone(r["missions"][0]["deferred"])
        r=self.port.run("p",self.services,approved=True,resume=True)
        self.assertEqual(r["status"],"completed")
        self.assertIsNone(r["missions"][0]["deferred"])
