"""D3: descoberta por digest, propostas limitadas, persistência e leitura real."""
import copy
import hashlib
import json
from pathlib import Path
import tempfile
import unittest
from impeto.core import Impeto, plan
from exegese.core import Interpreter
from executor_universal.core import Executor

ROOT=Path(__file__).resolve().parents[1]
def mission():
    m=json.loads((ROOT/"exemplos/mission.json").read_text())
    m["allowed_capabilities"]=["files.list","files.sha256","files.text_count"]
    m["budget"]["max_tasks"]=4
    m["criteria"]=[{"predicate_id":"files.locate_sha256","arguments":{"sha256":hashlib.sha256(b"target").hexdigest(),"max_candidates":3}}]
    return m

class D3(unittest.TestCase):
    def setUp(self):
        t=tempfile.TemporaryDirectory(); self.addCleanup(t.cleanup)
        self.base=Path(t.name);self.root=self.base/"root";self.root.mkdir()
        (self.root/"a.txt").write_bytes(b"wrong")
        (self.root/"b.txt").write_bytes(b"target")
        (self.root/"c.txt").write_bytes(b"other")
        self.m=mission()
        self.i=Impeto(self.base/"i.db");self.e=Executor(self.base/"e.db",self.root,self.m)
        self.x=Interpreter(self.base/"x.db",executor_catalog=self.e.catalog())
        self.addCleanup(lambda:self.i.close());self.addCleanup(lambda:self.e.close());self.addCleanup(lambda:self.x.close())
    def run_m(self,**kw):return self.i.run(self.m,self.x.translate,self.e.execute,lookup=self.e.lookup,**kw)
    def test_discover_target_after_mismatch(self):
        r=self.run_m()
        self.assertEqual(r["status"],"completed")
        self.assertEqual(r["discovery"]["found_path"],"b.txt")
        self.assertEqual([t["state"] for t in r["tasks"]],["succeeded","succeeded","succeeded","skipped"])
        self.assertEqual(self.e.db.execute("SELECT count(*) FROM receipts").fetchone()[0],3)
    def test_proposal_shortcuts_observations(self):
        r=self.run_m(proposer=lambda names:["b.txt","a.txt","c.txt"])
        self.assertEqual(r["discovery"]["proposal"],"proposal_accepted")
        self.assertEqual(r["discovery"]["found_path"],"b.txt")
        self.assertEqual(self.e.db.execute("SELECT count(*) FROM receipts").fetchone()[0],2)
    def test_reject_new_path_proposal(self):
        r=self.run_m(proposer=lambda names:["../../private","b.txt","a.txt"])
        self.assertEqual(r["discovery"]["proposal"],"proposal_rejected")
        self.assertEqual(r["status"],"completed")
        self.assertEqual(r["discovery"]["found_path"],"b.txt")
    def test_provider_exception_fallback(self):
        def fail(names): raise RuntimeError("fixture indisponível")
        r=self.run_m(proposer=fail)
        self.assertEqual(r["discovery"]["proposal"],"proposal_rejected")
        self.assertEqual(r["status"],"completed")
    def test_resume_with_discovery_persisted(self):
        r=self.run_m(max_steps=1,proposer=lambda names:list(reversed(names)))
        self.assertEqual(r["status"],"paused")
        self.assertEqual(r["discovery"]["phase"],"candidates")
        self.i.close();self.x.close();self.e.close()
        self.i=Impeto(self.base/"i.db");self.e=Executor(self.base/"e.db",self.root,self.m)
        self.x=Interpreter(self.base/"x.db",executor_catalog=self.e.catalog())
        with self.assertRaises(PermissionError): self.run_m()
        def must_not_call(names): raise AssertionError("não replanejar após persistência")
        r=self.run_m(resume=True,proposer=must_not_call)
        self.assertEqual(r["status"],"completed")
        self.assertEqual(r["discovery"]["proposal"],"proposal_accepted")
        self.assertEqual(r["discovery"]["found_task"],"task-003")
    def test_no_match_no_false_success(self):
        (self.root/"b.txt").write_bytes(b"wrong too")
        r=self.run_m()
        self.assertEqual(r["status"],"closed_incomplete")
        self.assertIsNone(r["discovery"]["found_path"])
        self.assertEqual([t["state"] for t in r["tasks"]],["succeeded"]*4)
    def test_budget_restricts_search(self):
        m=copy.deepcopy(self.m);m["budget"]["max_tasks"]=2
        with self.assertRaises(ValueError):plan(m)
        self.assertEqual(self.e.db.execute("SELECT count(*) FROM receipts").fetchone()[0],0)
    def test_caps_required(self):
        m=copy.deepcopy(self.m);m["allowed_capabilities"]=["files.list"]
        with self.assertRaises(PermissionError):plan(m)
    def test_cancel_expanded(self):
        r=self.run_m(max_steps=1)
        self.i.cancel(self.i.register(self.m))
        r=self.run_m(resume=True)
        self.assertEqual(r["status"],"cancelled")
        self.assertEqual(self.e.db.execute("SELECT count(*) FROM receipts").fetchone()[0],1)
    def test_empty_scope_no_false_success(self):
        for p in self.root.iterdir():p.unlink()
        r=self.run_m()
        self.assertEqual(r["status"],"closed_incomplete")
        self.assertEqual(r["discovery"]["phase"],"exhausted")
    def test_skip_unusable_name(self):
        (self.root/"ä.txt").write_bytes(b"target")
        (self.root/"b.txt").write_bytes(b"wrong")
        r=self.run_m()
        self.assertEqual(r["status"],"closed_incomplete")
        self.assertEqual(r["discovery"]["eligible"],3)
    def test_supported_text_criterion_in_normal_dag(self):
        self.e.close(); self.x.close()
        self.m["mission_id"]="text-mission"
        self.m["criteria"]=[{"predicate_id":"files.text_count.at_least","arguments":{"path":"a.txt","needle":"wrong","min_count":1}}]
        self.e=Executor(self.base/"text.db",self.root,self.m)
        self.x=Interpreter(self.base/"x.db",executor_catalog=self.e.catalog())
        self.assertEqual(self.run_m()["status"],"completed")
    def test_candidate_limit_no_false_absence(self):
        self.e.close();self.x.close()
        self.m["budget"]["max_tasks"]=2
        self.m["criteria"][0]["arguments"]["max_candidates"]=1
        self.e=Executor(self.base/"bounded.db",self.root,self.m)
        self.x=Interpreter(self.base/"bounded-x.db",executor_catalog=self.e.catalog())
        r=self.run_m()
        self.assertEqual(r["status"],"closed_incomplete")
        self.assertEqual(r["discovery"]["selected"],1)
        self.assertEqual(r["discovery"]["eligible"],3)
        self.assertEqual(self.e.db.execute("SELECT count(*) FROM receipts").fetchone()[0],2)
    def test_file_disappears_after_listing(self):
        self.run_m(max_steps=1)
        (self.root/"a.txt").unlink()
        r=self.run_m(resume=True)
        self.assertEqual(r["status"],"completed")
        self.assertEqual(r["tasks"][1]["state"],"failed")
        self.assertEqual(r["discovery"]["found_path"],"b.txt")
    def test_duplicate_proposal_rejected(self):
        r=self.run_m(proposer=lambda names:["b.txt","b.txt","a.txt"])
        self.assertEqual(r["discovery"]["proposal"],"proposal_rejected")
        self.assertEqual(r["status"],"completed")
    def test_goal_after_exact_step_boundary(self):
        r=self.run_m(max_steps=2,proposer=lambda names:["b.txt","a.txt","c.txt"])
        self.assertEqual(r["status"],"completed")
        self.assertEqual(r["discovery"]["found_task"],"task-002")

if __name__=="__main__":unittest.main(verbosity=2)
