import copy,hashlib,json,sqlite3,unittest
from impeto.core import LeaseBusy
from impeto.portfolio import Portfolio,key_for
from impeto.ipc import LocalWorker
from impeto.protocolo import canonical
from impeto.duration import capture,per_capability
import test_integracao_d8 as prior

class D10(unittest.TestCase):
    setUp=prior.D8.setUp
    workers=prior.D8.workers
    services=prior.D8.services
    count=prior.D8.count
    other=prior.D8.other
    def register(self,ms,**extra):
        self.port.register("p",ms,approved=True,policy={"max_steps":10,"weights":[1]*len(ms),**extra})
    def test_activation_persists_total_and_resume(self):
        self.register([self.m])
        r=self.port.activate("p","a",self.services,approved=True,tick_limit=2,chunk_ticks=1)
        self.assertEqual((r["activation"]["state"],r["activation"]["consumed_ticks"],self.count(self.m)),("open",1,1))
        self.port.close();self.port=Portfolio(self.p/"port.db",self.i)
        self.assertEqual(self.port.report("p")["active_activation"]["consumed_ticks"],1)
        with self.assertRaises(LeaseBusy):self.port.run("p",self.services,approved=True,resume=True)
        with self.assertRaises(PermissionError):self.port.activate("p","a",self.services,approved=True,tick_limit=2)
        r=self.port.activate("p","a",self.services,approved=True,resume=True,tick_limit=2)
        self.assertEqual((r["activation"]["state"],r["activation"]["consumed_ticks"],self.count(self.m)),("closed",2,2))
        self.assertNotIn("active_activation",r)
        r=self.port.activate("p","a",self.services,approved=True,resume=True,tick_limit=2)
        self.assertEqual(self.count(self.m),2)
    def test_crash_consumes_tick_and_recovery(self):
        self.register([self.m])
        def fail(m):raise RuntimeError("falha injetada")
        with self.assertRaises(RuntimeError):self.port.activate("p","a",fail,approved=True,tick_limit=2)
        r=self.port.report("p")
        with self.assertRaises(LeaseBusy):self.port.activate("p","a",self.services,approved=True,resume=True,tick_limit=2)
        self.port.recover_budget("p",r["budget"]["inflight"]["id"],confirmed_stopped=True)
        r=self.port.activate("p","a",self.services,approved=True,resume=True,tick_limit=2)
        self.assertEqual((r["activation"]["consumed_ticks"],self.count(self.m),r["budget"]["reserved_steps"]),(2,1,2))
    def test_activation_immutable_close_and_new_session(self):
        self.register([self.m])
        self.port.activate("p","a",self.services,approved=True,tick_limit=4,chunk_ticks=1)
        with self.assertRaises(PermissionError):self.port.activate("p","a",self.services,approved=True,resume=True,tick_limit=5)
        with self.assertRaises(LeaseBusy):self.port.activate("p","b",self.services,approved=True,tick_limit=3)
        with self.assertRaises(PermissionError):self.port.close_activation("p","a")
        self.port.close_activation("p","a",approved=True)
        r=self.port.activate("p","b",self.services,approved=True,tick_limit=3)
        self.assertEqual((r["status"],self.count(self.m),r["activation"]["consumed_ticks"]),("completed",3,2))
    def test_cancel_activation_not_reopened(self):
        self.register([self.m])
        self.port.activate("p","a",self.services,approved=True,tick_limit=4,chunk_ticks=1)
        self.port.cancel("p",approved=True)
        r=self.port.activate("p","a",self.services,approved=True,resume=True,tick_limit=4)
        self.assertEqual((r["status"],r["activation"]["state"],self.count(self.m)),("cancelled","closed",1))
    def test_observed_duration_dedup_and_scope(self):
        m=copy.deepcopy(self.m);m["allowed_capabilities"]=["files.sha256"]
        m["criteria"]=[{"predicate_id":"files.sha256.verified","arguments":{"path":n}} for n in ["a.txt","b.txt","c.txt"]]
        self.register([m],deadline_seconds=[120],seconds_per_task=5,learned_seconds=True)
        self.port.run("p",self.services,approved=True)
        self.assertEqual(self.count(m),3)
        seconds,learned,n=per_capability(self.port.db,m,"files.sha256",5)
        self.assertTrue(1<=seconds<=30 and learned and n==3)
        with self.port.db:capture(self.port.db,self.i,m)
        self.assertEqual(per_capability(self.port.db,m,"files.sha256",5),(seconds,True,3))
        other=copy.deepcopy(m);other["scope"]["project_id"]="isolated"
        self.assertEqual(per_capability(self.port.db,other,"files.sha256",5),(5,False,0))
        nextm=copy.deepcopy(m);nextm["mission_id"]="new-estimate"
        self.port.register("next",[nextm],approved=True,policy={"max_steps":4,"weights":[1],"deadline_seconds":[120],"seconds_per_task":5,"learned_seconds":True})
        r=self.port.report("next")["supervision"]["missions"][0]
        self.assertEqual((r["estimated_seconds"],r["learned_tasks"]),(3*seconds,3))
    def test_digest_and_size_criteria_independent(self):
        m=copy.deepcopy(self.m);m["allowed_capabilities"]=["files.sha256","files.stat"]
        m["criteria"]=[{"predicate_id":"files.sha256.equals","arguments":{"path":"a.txt","sha256":"0"*64}},
                       {"predicate_id":"files.stat.size_at_most","arguments":{"path":"a.txt","max_bytes":2}}]
        x,e,_=self.workers(m);r=self.i.run(m,x.translate,e.execute,lookup=e.lookup)
        self.assertEqual((r["status"],[t["state"] for t in r["tasks"]]),("closed_incomplete",["failed","failed"]))
        with self.port.db:capture(self.port.db,self.i,m)
        self.assertEqual(per_capability(self.port.db,m,"files.sha256",5),(5,False,0))
    def test_real_strict_worker_and_explicit_seed(self):
        m=copy.deepcopy(self.m);m["allowed_capabilities"]=["files.list","files.sha256"];m["criteria"]=[
            {"predicate_id":"files.list.contains_any","arguments":{"min_count":1}},
            {"predicate_id":"files.sha256.equals","arguments":{"path":"a.txt","sha256":hashlib.sha256(b"one").hexdigest()}},
            {"predicate_id":"files.list.contains_any","arguments":{"min_count":1}}]
        ec=self.p/"strict-e.json";xc=self.p/"strict-x.json";edb=self.p/"strict.db"
        ec.write_text(canonical({"mission":m,"db":str(edb),"root":str(self.root),"strict_static":True}))
        e=LocalWorker("executor",prior.PEERS/"EXECUTOR-UNIVERSAL/programa",ec,m)
        xc.write_text(canonical({"mission":m,"db":str(self.p/"strict-x.db"),"catalog":e.catalog()}))
        x=LocalWorker("exegese",prior.PEERS/"EXEGESE/programa",xc,m)
        self.assertEqual(x.seed_choices(m),[1,3])
        self.assertTrue(x.diagnose_objective(m,list_first=True,seed_index=3)["ready"])
        cs=x.preview_objective(m,list_first=True,seed_index=3)
        self.i.register_proposal(m,cs,approved=True)
        r=self.i.run(m,x.translate,e.execute,lookup=e.lookup)
        self.assertEqual(r["status"],"completed")
        with sqlite3.connect(edb) as db:self.assertEqual(db.execute("SELECT count(*) FROM receipts").fetchone()[0],3)
    def test_comparative_policies_bounded_two_ticks(self):
        def pair(tag):
            a=copy.deepcopy(self.m);b=self.other()
            for i,m in enumerate((a,b)):
                m["mission_id"]=f"{tag}-{i}";m["criteria"]=m["criteria"][:2]
            return a,b
        a,b=pair("weighted");self.port.register("weighted",[a,b],approved=True,policy={"max_steps":2,"weights":[1,1]})
        self.port.run("weighted",self.services,approved=True)
        self.assertEqual((self.count(a),self.count(b)),(1,1))
        c,d=pair("deadline");self.port.register("deadline",[c,d],approved=True,policy={"max_steps":2,"weights":[1,1],"deadline_seconds":[120,20],"seconds_per_task":5})
        self.port.run("deadline",self.services,approved=True)
        self.assertEqual((self.count(c),self.count(d)),(0,2))
        self.assertEqual(self.i.report(key_for(d))["status"],"completed")
