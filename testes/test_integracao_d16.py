"""D16: critérios conjuntos e redução de estados sem despachos adicionais."""
import copy
import hashlib
import json
import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import patch
from impeto.core import Impeto, plan
from exegese.core import Interpreter
from executor_universal.core import Executor

def criterion(pred, **args):
    return {"predicate_id": pred, "arguments": args}

class D16(unittest.TestCase):
    def setUp(self):
        temp=tempfile.TemporaryDirectory(); self.addCleanup(temp.cleanup)
        self.p=Path(temp.name); self.root=self.p/"root"; self.root.mkdir()
        (self.root/"a.txt").write_bytes(b"alpha")
        (self.root/"b.txt").write_bytes(b"beta")
        self.m=json.loads((Path(__file__).resolve().parents[1]/"exemplos/mission.json").read_text())
        self.m["allowed_capabilities"]=["files.list","files.stat","files.sha256","files.text_count"]
        self.m["budget"].update(max_tasks=4,max_duration_seconds=10)
        self.m["criteria"]=[criterion("files.stat.size_is",path="a.txt",bytes=9),
            criterion("files.sha256.verified",path="a.txt"),criterion("files.sha256.verified",path="b.txt")]
        self.i=Impeto(self.p/"i.db"); self.addCleanup(self.i.close)

    def workers(self):
        self.e=Executor(self.p/"e.db",self.root,self.m);self.addCleanup(self.e.close)
        self.x=Interpreter(self.p/"x.db",executor_catalog=self.e.catalog());self.addCleanup(self.x.close)

    def run_m(self,dispatch=None,**kwargs):
        return self.i.run(self.m,self.x.translate,dispatch or self.e.execute,lookup=self.e.lookup,**kwargs)

    def search(self,target=b"alpha"):
        self.m["criteria"]=[criterion("files.locate_sha256",sha256=hashlib.sha256(target).hexdigest(),max_candidates=2)]
        self.workers()

    def test_conflicting_sizes_refused_before_registration(self):
        self.m["criteria"] += [criterion("files.stat.size_at_most",path="a.txt",max_bytes=8)]
        with self.assertRaises(ValueError): self.i.register(self.m)
        self.assertEqual(self.i.db.execute("SELECT count(*) FROM missions").fetchone()[0],0)

    def test_conflicting_hashes_refused(self):
        self.m["criteria"]=[criterion("files.sha256.equals",path="a.txt",sha256="a"*64),
                            criterion("files.sha256.equals",path="a.txt",sha256="b"*64)]
        with self.assertRaises(ValueError): plan(self.m)

    def test_utf8_minimum_bytes_conflict(self):
        self.m["criteria"]=[criterion("files.stat.size_at_most",path="a.txt",max_bytes=5),
                            criterion("files.text_count.at_least",path="a.txt",needle="é",min_count=3)]
        with self.assertRaises(ValueError): plan(self.m)

    def test_compatible_criteria_keep_task_ids_and_different_paths(self):
        self.m["criteria"]=[criterion("files.stat.size_is",path="a.txt",bytes=5),
                            criterion("files.stat.size_at_most",path="a.txt",max_bytes=5),
                            criterion("files.stat.size_is",path="b.txt",bytes=4)]
        self.assertEqual([t["id"] for t in plan(self.m)],["task-001","task-002","task-003"])
        self.workers();self.assertEqual(self.run_m()["status"],"completed")

    def test_quantum_boundary_reduces_transitive_blocking(self):
        self.workers()
        r=self.run_m(max_steps=1,dependencies={"task-002":["task-001"],"task-003":["task-002"]})
        self.assertEqual((r["status"],[t["state"] for t in r["tasks"]]),("closed_incomplete",["failed","blocked","blocked"]))
        self.assertEqual(self.e.db.execute("SELECT count(*) FROM receipts").fetchone()[0],1)

    def test_quantum_boundary_preserves_independent_pending(self):
        self.workers()
        r=self.run_m(max_steps=1,dependencies={"task-002":["task-001"]})
        self.assertEqual([t["state"] for t in r["tasks"]],["failed","blocked","pending"])
        self.assertEqual(self.run_m(resume=True,max_steps=1)["status"],"closed_incomplete")

    def test_cancel_during_match_keeps_proved_goal(self):
        self.search()
        key=self.i.register(self.m)
        def execute(c):
            out=self.e.execute(c)
            if c["task_id"]=="task-002":self.i.cancel(key)
            return out
        r=self.run_m(execute,max_steps=2)
        self.assertEqual((r["status"],r["discovery"]["phase"]),("completed","matched"))
        self.assertEqual(r["discovery"]["found_path"],"a.txt")
        self.assertEqual([t["state"] for t in r["tasks"]],["succeeded","succeeded","skipped"])

    def test_cancel_boundary_does_not_leave_static_mission_paused(self):
        self.workers();key=self.i.register(self.m)
        def execute(c):
            out=self.e.execute(c);self.i.cancel(key);return out
        r=self.run_m(execute,max_steps=1)
        self.assertEqual((r["status"],[t["state"] for t in r["tasks"]]),("cancelled",["failed","cancelled","cancelled"]))

    def test_deadline_boundary_closes_remaining_without_dispatch(self):
        self.workers();clock=[time.time()]
        def execute(c):
            out=self.e.execute(c);clock[0]+=11;return out
        with patch("impeto.core.time.time",side_effect=lambda:clock[0]):
            r=self.run_m(execute,max_steps=1)
        self.assertEqual((r["status"],[t["state"] for t in r["tasks"]]),("closed_incomplete",["failed","blocked","blocked"]))
        self.assertEqual(self.e.db.execute("SELECT count(*) FROM receipts").fetchone()[0],1)

    def test_cancel_after_last_observed_nonmatch_keeps_exhaustion(self):
        self.search(b"absent");key=self.i.register(self.m)
        def execute(c):
            out=self.e.execute(c)
            if c["task_id"]=="task-003":self.i.cancel(key)
            return out
        r=self.run_m(execute,max_steps=3)
        self.assertEqual((r["status"],r["discovery"]["phase"]),("closed_incomplete","exhausted"))

    def test_invalid_quantum_never_registers(self):
        self.workers()
        with self.assertRaises(ValueError):self.run_m(max_steps=0)
        self.assertEqual(self.i.db.execute("SELECT count(*) FROM missions").fetchone()[0],0)

    def test_late_empty_list_not_proof_of_timely_exhaustion(self):
        for p in self.root.iterdir():p.unlink()
        self.search();clock=[time.time()]
        def execute(c):
            out=self.e.execute(c);clock[0]+=11;return out
        with patch("impeto.core.time.time",side_effect=lambda:clock[0]):
            r=self.run_m(execute,max_steps=1)
        self.assertEqual((r["status"],r["discovery"]["phase"]),("closed_incomplete","blocked"))
        self.assertIn("prazo",r["tasks"][0]["reason"])

    def test_resume_after_interruption_between_receipt_and_discovery(self):
        self.search()
        def reject(c):raise PermissionError("fixture sem observação")
        # Interromper após persistir o retorno, antes da redução final.
        actual=self.i._finish
        def finish(*a,**kw):
            actual(*a,**kw)
            raise RuntimeError("interrupção simulada após commit")
        with patch.object(self.i,"_finish",side_effect=finish):
            with self.assertRaises(RuntimeError):self.run_m(reject,max_steps=1)
        key=self.i.register(self.m)
        self.assertEqual(self.i.report(key)["status"],"paused")
        r=self.run_m(lambda c:self.fail("não despachar novamente"),resume=True)
        self.assertEqual((r["status"],r["discovery"]["phase"]),("closed_incomplete","blocked"))

    def test_cancel_before_new_wave_no_materialization(self):
        self.m["allowed_capabilities"].append("files.line_count")
        self.m["criteria"]=[criterion("files.locate_lines",min_lines=2,max_candidates=2,wave_size=1)]
        self.workers();key=self.i.register(self.m)
        def execute(c):
            out=self.e.execute(c)
            if c["task_id"]=="task-002":self.i.cancel(key)
            return out
        r=self.run_m(execute,max_steps=2)
        self.assertEqual((r["status"],r["discovery"]["materialized"]),("cancelled",1))
        self.assertEqual(len(r["tasks"]),2)
