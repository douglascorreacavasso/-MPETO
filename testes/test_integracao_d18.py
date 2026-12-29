"""D18: prova durável precede cancelamento e relatório não mistura snapshots."""
import hashlib,json,sqlite3,tempfile,unittest,subprocess,sys,time,os
from pathlib import Path
from unittest.mock import patch
from impeto.core import Impeto, TRANSLATION_DEFERRED
from impeto.portfolio import Portfolio
from exegese.core import Interpreter
from executor_universal.core import Executor

class D18(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory();self.addCleanup(tmp.cleanup)
        self.p=Path(tmp.name);self.root=self.p/"root";self.root.mkdir()
        (self.root/"a.txt").write_bytes(b"alpha");(self.root/"b.txt").write_bytes(b"beta")
        self.m=json.loads((Path(__file__).resolve().parents[1]/"exemplos/mission.json").read_text())
        self.m["allowed_capabilities"]=["files.list","files.sha256","files.line_count"]
        self.m["budget"].update(max_tasks=3)
        self.m["criteria"]=[{"predicate_id":"files.locate_sha256","arguments":{"sha256":hashlib.sha256(b"alpha").hexdigest(),"max_candidates":2}}]
        self.i=Impeto(self.p/"i.db");self.addCleanup(self.i.close)
    def workers(self):
        self.x=Interpreter(self.p/"x.db");self.e=Executor(self.p/"e.db",self.root,self.m)
        self.addCleanup(self.x.close);self.addCleanup(self.e.close)
    def interrupted(self,tid):
        self.workers();key=self.i.register(self.m)
        actual=self.i._finish
        def finish(*args,**kwargs):
            actual(*args,**kwargs)
            if args[2]==tid:raise RuntimeError("interrupção após commit")
        with patch.object(self.i,"_finish",side_effect=finish):
            with self.assertRaisesRegex(RuntimeError,"interrupção"):self.i.run(self.m,self.x.translate,self.e.execute,lookup=self.e.lookup)
        self.assertEqual(self.i.report(key)["status"],"paused")
        return key
    def cancel_port(self,key):
        p=Portfolio(self.p/"port.db",self.i);self.addCleanup(p.close)
        p.register("p",[self.m],approved=True,policy={"max_steps":5,"weights":[1]})
        r=p.cancel("p",approved=True)
        return r,r["missions"][0]["report"]
    def test_cancel_after_match_commit_preserves_completed(self):
        key=self.interrupted("task-002")
        p,r=self.cancel_port(key)
        self.assertEqual((p["status"],r["status"],r["discovery"]["phase"]),("completed","completed","matched"))
        self.assertEqual(r["discovery"]["found_path"],"a.txt")
        self.assertEqual([t["state"] for t in r["tasks"]],["succeeded","succeeded","skipped"])
        self.assertEqual(self.e.db.execute("SELECT count(*) FROM receipts").fetchone()[0],2)
    def test_cancel_after_last_nonmatch_preserves_exhaustion(self):
        self.m["criteria"][0]["arguments"]["sha256"]="0"*64
        key=self.interrupted("task-003")
        _,r=self.cancel_port(key)
        self.assertEqual((r["status"],r["discovery"]["phase"]),("closed_incomplete","exhausted"))
    def test_cancel_after_empty_seed_preserves_exhaustion(self):
        for f in self.root.iterdir():f.unlink()
        key=self.interrupted("task-001")
        _,r=self.cancel_port(key)
        self.assertEqual((r["status"],r["discovery"]["phase"]),("closed_incomplete","exhausted"))
    def test_cancel_between_waves_does_not_expand(self):
        self.m["criteria"]=[{"predicate_id":"files.locate_lines","arguments":{"min_lines":2,"max_candidates":2,"wave_size":1}}]
        key=self.interrupted("task-002")
        _,r=self.cancel_port(key)
        self.assertEqual((r["status"],r["discovery"]["materialized"],len(r["tasks"])),("cancelled",1,2))
    def test_cancel_after_seed_commit_does_not_materialize(self):
        key=self.interrupted("task-001")
        _,r=self.cancel_port(key)
        self.assertEqual((r["status"],len(r["tasks"])),("cancelled",1))
    def test_report_snapshot_on_concurrent_discovery_commit(self):
        key=self.i.register(self.m)
        self.i.db.execute("PRAGMA journal_mode=WAL")
        self.workers()
        # On a second connection perform a real atomic expansion between the
        # report task query and discovery query. The first read must remain old.
        other=Impeto(self.p/"i.db");self.addCleanup(other.close)
        fired=[]
        def trace(sql):
            if "SELECT phase,eligible,selected,proposal" in sql and not fired:
                fired.append(True)
                other.run(self.m,self.x.translate,self.e.execute,max_steps=1,lookup=self.e.lookup)
        self.i.db.set_trace_callback(trace)
        try:r=self.i.report(key)
        finally:self.i.db.set_trace_callback(None)
        self.assertTrue(fired)
        self.assertEqual((r["discovery"]["phase"],len(r["tasks"]),r["tasks"][0]["state"]),("discovering",1,"pending"))
        after=self.i.report(key);self.assertEqual((after["discovery"]["phase"],len(after["tasks"])),("candidates",3))
    def test_abrupt_process_exit_after_proof_then_confirmed_cancel(self):
        key=self.i.register(self.m)
        p=Portfolio(self.p/"p.db",self.i);self.addCleanup(p.close)
        p.register("p",[self.m],approved=True,policy={"max_steps":5,"weights":[1]})
        script="""import json,os,sys
from impeto.core import Impeto
from exegese.core import Interpreter
from executor_universal.core import Executor
from pathlib import Path
p=Path(sys.argv[1]);m=json.loads(sys.argv[2])
i=Impeto(p/'i.db');x=Interpreter(p/'x.db');e=Executor(p/'e.db',p/'root',m)
finish=i._finish
def stop(*a,**kw):
    finish(*a,**kw)
    if a[2]=='task-002':os._exit(73)
i._finish=stop
i.run(m,x.translate,e.execute,lookup=e.lookup)
"""
        out=subprocess.run([sys.executable,"-c",script,str(self.p),json.dumps(self.m)],capture_output=True,timeout=20)
        self.assertEqual(out.returncode,73,out.stderr.decode())
        self.assertEqual(self.i.report(key)["tasks"][1]["state"],"succeeded")
        # No inferred process death: the first cancel waits for confirmation.
        r=p.cancel("p",approved=True);self.assertTrue(r["supervision"]["cancellation_pending"])
        with patch("impeto.core.time.time",return_value=time.time()+61):
            r=p.reconcile_cancel("p",confirmed_stopped=True)
        self.assertEqual(r["status"],"completed")
        self.assertEqual(r["missions"][0]["report"]["discovery"]["found_path"],"a.txt")
        self.assertFalse(r["supervision"]["cancellation_pending"])
    def test_terminal_report_hides_stale_deferred_after_external_completion(self):
        self.workers();p=Portfolio(self.p/"p.db",self.i);self.addCleanup(p.close)
        p.register("p",[self.m],approved=True,policy={"max_steps":5,"weights":[1]})
        def lost(*args):raise ConnectionError("offline")
        first=p.run("p",lambda m:(lost,self.e.execute,self.e.lookup),approved=True)
        self.assertIsNotNone(first["missions"][0]["deferred"])
        self.i.run(self.m,self.x.translate,self.e.execute,lookup=self.e.lookup,resume=True)
        r=p.report("p");self.assertEqual(r["status"],"completed");self.assertIsNone(r["missions"][0]["deferred"])
        self.assertEqual(r["budget"]["reserved_steps"],first["budget"]["reserved_steps"])
