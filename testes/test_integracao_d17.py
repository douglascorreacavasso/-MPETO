"""D17: ausência de trabalhador não é falha de objetivo; recuperação sem novo efeito."""
import copy
import json
import sqlite3
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from impeto.core import Impeto
from impeto.ipc import LocalWorker
from impeto.portfolio import Portfolio
from impeto.protocolo import canonical
from exegese.core import Interpreter
from executor_universal.core import Executor

ROOT=Path(__file__).resolve().parents[1];PEERS=ROOT.parent

class D17(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory();self.addCleanup(tmp.cleanup)
        self.p=Path(tmp.name);self.root=self.p/"root";self.root.mkdir()
        (self.root/"a.txt").write_bytes(b"alpha");(self.root/"b.txt").write_bytes(b"beta")
        self.m=json.loads((ROOT/"exemplos/mission.json").read_text())
        self.m["allowed_capabilities"]=["files.stat","files.sha256"]
        self.m["criteria"]=[{"predicate_id":"files.stat.size_is","arguments":{"path":"a.txt","bytes":5}},
            {"predicate_id":"files.sha256.verified","arguments":{"path":"a.txt"}},
            {"predicate_id":"files.sha256.verified","arguments":{"path":"b.txt"}}]
        self.m["budget"].update(max_tasks=3,max_attempts_per_task=2)
        self.i=Impeto(self.p/"i.db");self.addCleanup(self.i.close)
        self.x,self.e=self.peers(self.m,"one")

    def peers(self,m,tag):
        e=Executor(self.p/(tag+"-e.db"),self.root,m);self.addCleanup(e.close)
        x=Interpreter(self.p/(tag+"-x.db"),executor_catalog=e.catalog());self.addCleanup(x.close)
        return x,e

    def run_m(self,**kw):
        translate=kw.pop("translate",self.x.translate);execute=kw.pop("execute",self.e.execute)
        lookup=kw.pop("lookup",self.e.lookup)
        return self.i.run(self.m,translate,execute,lookup=lookup,**kw)

    def test_translation_outage_preserves_pending_and_independents(self):
        calls=[]
        def tr(m,tid,*args):
            calls.append(tid)
            if tid=="task-001":raise ConnectionError("fixture offline")
            return self.x.translate(m,tid,*args)
        r=self.run_m(translate=tr,dependencies={"task-002":["task-001"]})
        self.assertEqual([t["state"] for t in r["tasks"]],["pending","pending","succeeded"])
        self.assertEqual(calls,["task-001","task-003"])
        self.assertEqual(r["tasks"][0]["attempts"],0)
        self.assertEqual(r["status"],"paused")
        r=self.run_m(resume=True);self.assertEqual(r["status"],"completed")

    def test_all_translation_outages_bounded_without_quantum(self):
        calls=[]
        def tr(m,tid,*args):
            calls.append(tid);raise TimeoutError("fixture timeout")
        r=self.run_m(translate=tr)
        self.assertEqual(r["status"],"paused")
        self.assertEqual(calls,["task-001","task-002","task-003"])
        self.assertEqual([t["attempts"] for t in r["tasks"]],[0,0,0])

    def test_translation_denial_still_terminal(self):
        def tr(m,tid,*args):
            if tid=="task-001":raise PermissionError("regra de autorização")
            return self.x.translate(m,tid,*args)
        r=self.run_m(translate=tr,dependencies={"task-002":["task-001"]})
        self.assertEqual([t["state"] for t in r["tasks"]],["failed","blocked","succeeded"])

    def test_lookup_unavailable_no_replay_then_recover(self):
        calls=[]
        def dispatch(c):
            calls.append(c["task_id"]);out=self.e.execute(c)
            if c["task_id"]=="task-001":raise ConnectionError("recibo perdido")
            return out
        def lost(c):raise TimeoutError("consulta fora")
        r=self.run_m(execute=dispatch,lookup=lost,dependencies={"task-002":["task-001"]})
        self.assertEqual([t["state"] for t in r["tasks"]],["dispatching","pending","succeeded"])
        self.assertEqual(calls,["task-001","task-003"])
        self.assertEqual(r["tasks"][0]["attempts"],1)
        r=self.run_m(resume=True)
        self.assertEqual(r["status"],"completed")
        self.assertEqual(r["tasks"][0]["attempts"],1)

    def test_unavailable_lookup_at_attempt_limit_stays_recoverable(self):
        self.m["budget"]["max_attempts_per_task"]=1
        # Trabalhadores vinculados à nova missão antes da execução.
        x,e=self.peers(self.m,"limit")
        def dispatch(c):
            out=e.execute(c)
            if c["task_id"]=="task-001":raise ConnectionError("perdido")
            return out
        def lost(c):raise ConnectionError("lookup offline")
        r=self.run_m(translate=x.translate,execute=dispatch,lookup=lost)
        self.assertEqual(r["tasks"][0]["state"],"dispatching")
        self.assertEqual(r["tasks"][0]["attempts"],1)
        r=self.run_m(translate=x.translate,execute=e.execute,lookup=e.lookup,resume=True)
        self.assertEqual(r["status"],"completed")

    def test_negative_lookup_allows_retry(self):
        seen=[]
        def dispatch(c):
            seen.append(c["task_id"])
            if seen==["task-001"]:raise ConnectionError("antes de executar")
            return self.e.execute(c)
        r=self.run_m(execute=dispatch)
        self.assertEqual(r["status"],"completed")
        self.assertEqual(r["tasks"][0]["attempts"],2)

    def test_replay_denial_does_not_prove_previous_effect_absent(self):
        seen=[]
        def dispatch(c):
            if c["task_id"]=="task-001":
                seen.append(c["task_id"])
                if len(seen)==1:raise ConnectionError("efeito não confirmado")
                raise PermissionError("negado no replay")
            return self.e.execute(c)
        r=self.run_m(execute=dispatch,lookup=lambda c:None)
        self.assertEqual(r["tasks"][0]["state"],"uncertain")
        self.assertEqual(r["tasks"][0]["attempts"],2)

    def test_cancel_after_temporary_translation_closes_pending(self):
        key=self.i.register(self.m)
        def tr(*args):
            self.i.cancel(key);raise ConnectionError("offline")
        r=self.run_m(translate=tr,max_steps=1)
        self.assertEqual((r["status"],[t["state"] for t in r["tasks"]]),("cancelled",["cancelled"]*3))

    def test_portfolio_defers_mission_and_runs_others_without_refund(self):
        other=copy.deepcopy(self.m);other["mission_id"]="other"
        xx,ee=self.peers(other,"other")
        port=Portfolio(self.p/"port.db",self.i);self.addCleanup(port.close)
        port.register("p",[self.m,other],approved=True,policy={"max_steps":7,"weights":[1,1]})
        seen=[]
        def offline(*args):seen.append(args[1]);raise ConnectionError("offline")
        def services(m):
            return (offline,self.e.execute,self.e.lookup) if m==self.m else (xx.translate,ee.execute,ee.lookup)
        r=port.run("p",services,approved=True)
        self.assertEqual((r["status"],r["missions"][0]["report"]["status"],r["missions"][1]["report"]["status"]),("paused","paused","completed"))
        self.assertEqual((seen,r["budget"]["reserved_steps"],r["budget"]["remaining_steps"]),(["task-001"],4,3))
        self.assertIsNotNone(r["missions"][0]["deferred"])
        states=[x[0] for x in port.db.execute("SELECT state FROM reservations ORDER BY id")]
        self.assertEqual(states.count("deferred"),1)
        r=port.run("p",lambda m:(self.x.translate,self.e.execute,self.e.lookup) if m==self.m else (xx.translate,ee.execute,ee.lookup),approved=True,resume=True)
        self.assertEqual((r["status"],r["budget"]["reserved_steps"]),("completed",7))

    def test_legacy_portfolio_deferred_finite(self):
        port=Portfolio(self.p/"legacy.db",self.i);self.addCleanup(port.close)
        port.register("p",[self.m],approved=True)
        calls=[]
        def tr(*args):calls.append(args[1]);raise sqlite3.OperationalError("busy")
        r=port.run("p",lambda m:(tr,self.e.execute,self.e.lookup),approved=True,max_ticks=8)
        self.assertEqual((r["status"],calls,r["ticks"]),("paused",["task-001"],1))

    def test_real_worker_d16_diagnostic_reaches_client(self):
        m=copy.deepcopy(self.m)
        m["criteria"][1]={"predicate_id":"files.stat.size_at_most","arguments":{"path":"a.txt","max_bytes":4}}
        config=self.p/"diag.json";config.write_text(canonical({"mission":m,"db":str(self.p/"diag.db"),"catalog":self.e.catalog()}))
        worker=LocalWorker("exegese",PEERS/"EXEGESE/programa",config,m)
        result=worker.diagnose_objective(m)
        self.assertFalse(result["ready"])
        self.assertEqual([i["criterion_index"] for i in result["issues"]],[1,2])

    def test_client_never_splits_dependency_string(self):
        config=self.p/"deps.json";config.write_text(canonical({"mission":self.m,"db":str(self.p/"deps.db"),"catalog":self.e.catalog()}))
        worker=LocalWorker("exegese",PEERS/"EXEGESE/programa",config,self.m)
        with self.assertRaises(ValueError):worker.translate(self.m,"task-001","verificar tamanho de a.txt","abc")
        self.assertFalse((self.p/"deps.db").exists())

    def test_worker_launch_resource_error_is_transient(self):
        config=self.p/"launch.json";config.write_text("{}")
        worker=LocalWorker("exegese",PEERS/"EXEGESE/programa",config,self.m)
        with patch("impeto.ipc.subprocess.run",side_effect=PermissionError(13,"fixture denied")):
            with self.assertRaises(ConnectionError):worker.catalog()

    def test_real_worker_database_unavailable_then_recovers(self):
        config=self.p/"offline.json";db=self.p/"offline"/"x.db"
        config.write_text(canonical({"mission":self.m,"db":str(db),"catalog":self.e.catalog()}))
        worker=LocalWorker("exegese",PEERS/"EXEGESE/programa",config,self.m)
        r=self.run_m(translate=worker.translate)
        self.assertEqual((r["status"],[t["attempts"] for t in r["tasks"]]),("paused",[0,0,0]))
        db.parent.mkdir()
        r=self.run_m(translate=worker.translate,resume=True)
        self.assertEqual(r["status"],"completed")
        with sqlite3.connect(db) as c:self.assertEqual(c.execute("SELECT count(*) FROM interpretations").fetchone()[0],3)

    def test_missing_persisted_command_never_retranslated_on_resume(self):
        def dispatch(cmd):raise ConnectionError("despacho não confirmado")
        r=self.run_m(execute=dispatch,max_steps=1)
        self.assertEqual(r["tasks"][0]["state"],"dispatching")
        with self.i.db:self.i.db.execute("UPDATE journal SET command=NULL WHERE task='task-001'")
        calls=[]
        def tr(*args):
            calls.append(args[1]);return self.x.translate(*args)
        r=self.run_m(translate=tr,resume=True,max_steps=1)
        self.assertEqual(calls,[])
        self.assertEqual(r["tasks"][0]["state"],"uncertain")
        self.assertEqual(r["tasks"][0]["attempts"],1)

    def test_client_rejects_forged_conflicting_indices(self):
        m=copy.deepcopy(self.m);m["criteria"][1]={"predicate_id":"files.stat.size_at_most","arguments":{"path":"a.txt","max_bytes":4}}
        config=self.p/"fake.txt";config.write_text("{}")
        worker=LocalWorker("exegese",PEERS/"EXEGESE/programa",config,m)
        with patch.object(worker,"call",return_value={"ready":False,"issues":[{"criterion_index":3,"code":"contradictory_criteria","fields":[]}]}):
            with self.assertRaises(ValueError):worker.diagnose_objective(m)
