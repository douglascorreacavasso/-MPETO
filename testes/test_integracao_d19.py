"""D19: coerência temporal e semântica do recibo antes de decidir a missão."""
import copy,json,tempfile,unittest
from pathlib import Path
from impeto.core import Impeto
from exegese.core import Interpreter
from executor_universal.core import Executor

class D19(unittest.TestCase):
    def setUp(self):
        t=tempfile.TemporaryDirectory();self.addCleanup(t.cleanup);p=Path(t.name)
        root=p/"root";root.mkdir();(root/"a.txt").write_text("alpha")
        self.m=json.loads((Path(__file__).resolve().parents[1]/"exemplos/mission.json").read_text())
        self.m["allowed_capabilities"]=["files.stat","files.sha256"]
        self.m["criteria"]=[{"predicate_id":"files.stat.size_is","arguments":{"path":"a.txt","bytes":5}},
           {"predicate_id":"files.sha256.verified","arguments":{"path":"a.txt"}}]
        self.m["budget"]["max_tasks"]=2
        self.i=Impeto(p/"i.db");self.x=Interpreter(p/"x.db");self.e=Executor(p/"e.db",root,self.m)
        for x in (self.i,self.x,self.e):self.addCleanup(x.close)
    def run_modified(self,mutate):
        def execute(c):
            r,e=self.e.execute(c)
            return mutate(r,e) if c["task_id"]=="task-001" else (r,e)
        return self.i.run(self.m,self.x.translate,execute,lookup=self.e.lookup,dependencies={"task-002":["task-001"]})
    def test_reversed_receipt_is_uncertain_and_blocks_child(self):
        def mutate(r,e):r.update(started_at="2026-12-29T10:00:02Z",ended_at="2026-12-29T10:00:01Z");return r,e
        r=self.run_modified(mutate)
        self.assertEqual([t["state"] for t in r["tasks"]],["uncertain","blocked"])
        self.assertIsNone(r["tasks"][0]["receipt"])
        self.assertEqual(self.e.db.execute("SELECT count(*) FROM receipts").fetchone()[0],1)
    def test_nonproof_with_success_hash_is_not_known_failure(self):
        def mutate(r,e):r.update(status="failed",effect_status="none");r["verification"]["status"]="failed";return r,None
        r=self.run_modified(mutate)
        self.assertEqual([t["state"] for t in r["tasks"]],["uncertain","blocked"])
        self.assertIsNone(r["tasks"][0]["receipt"])
    def test_offset_chronology_uses_instants_not_text(self):
        def mutate(r,e):r.update(started_at="2026-12-29T12:00:00+02:00",ended_at="2026-12-29T10:00:01Z");return r,e
        r=self.run_modified(mutate);self.assertEqual(r["status"],"completed")
    def test_submicrosecond_reversal_is_uncertain(self):
        def mutate(r,e):r.update(started_at="2026-12-29T10:00:00.1234569Z",ended_at="2026-12-29T10:00:00.1234561Z");return r,e
        r=self.run_modified(mutate);self.assertEqual(r["tasks"][0]["state"],"uncertain")
    def test_failed_with_empty_proof_still_known_failure(self):
        def mutate(r,e):
            r.update(status="failed",effect_status="none",verification={"verifier":r["verification"]["verifier"],"status":"failed","checks":[]})
            return r,None
        r=self.run_modified(mutate);self.assertEqual([t["state"] for t in r["tasks"]],["failed","blocked"])
        self.assertIsNotNone(r["tasks"][0]["receipt"])
