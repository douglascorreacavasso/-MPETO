"""D15: decisões por evidência, falha, reconciliação e busca delimitada."""
import hashlib
import json
import tempfile
import unittest
from pathlib import Path
from impeto.core import Impeto
from impeto.protocolo import digest
from exegese.core import Interpreter
from executor_universal.core import Executor

class DecisionTests(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.base=Path(tmp.name)
        self.root=self.base/"root"; self.root.mkdir()
        (self.root/"a.txt").write_text("alpha")
        (self.root/"b.txt").write_text("beta")
        self.m=json.loads((Path(__file__).resolve().parents[1]/"exemplos/mission.json").read_text())
        self.m["allowed_capabilities"]=["files.list","files.stat","files.sha256"]
        self.m["budget"]["max_tasks"]=3
        self.m["criteria"]=[{"predicate_id":"files.stat.size_is","arguments":{"path":"a.txt","bytes":9}},
                             {"predicate_id":"files.sha256.verified","arguments":{"path":"b.txt"}}]

    def open(self):
        self.i=Impeto(self.base/"i.db"); self.addCleanup(self.i.close)
        self.e=Executor(self.base/"e.db",self.root,self.m); self.addCleanup(self.e.close)
        self.x=Interpreter(self.base/"x.db",executor_catalog=self.e.catalog()); self.addCleanup(self.x.close)

    def run_m(self, dispatch=None, **kwargs):
        return self.i.run(self.m,self.x.translate,dispatch or self.e.execute,lookup=self.e.lookup,**kwargs)

    def search(self):
        self.m["criteria"]=[{"predicate_id":"files.locate_sha256","arguments":{"sha256":hashlib.sha256(b"target").hexdigest(),"max_candidates":2}}]
        self.open()

    def test_negative_criterion_retains_proof_and_independent_continues(self):
        self.open()
        r=self.run_m()
        self.assertEqual([t["state"] for t in r["tasks"]],["failed","succeeded"])
        self.assertEqual(r["tasks"][0]["receipt"]["status"],"succeeded")
        self.assertEqual(json.loads(self.i.db.execute("SELECT evidence FROM journal WHERE task='task-001'").fetchone()[0])["bytes"],5)
        self.assertIn("critério",r["tasks"][0]["reason"])

    def test_uncertain_receipt_blocks_descendant(self):
        self.open()
        def dispatch(c):
            r,e=self.e.execute(c)
            r.update(status="uncertain",effect_status="unknown",verification={"verifier":c["verifier"],"status":"inconclusive","checks":[]})
            return r,None
        r=self.run_m(dispatch,dependencies={"task-002":["task-001"]})
        self.assertEqual([t["state"] for t in r["tasks"]],["uncertain","blocked"])
        self.assertEqual(r["tasks"][0]["receipt"]["status"],"uncertain")
        self.assertEqual(self.e.db.execute("SELECT count(*) FROM receipts").fetchone()[0],1)

    def test_corrupted_evidence_not_known_failure(self):
        self.open()
        def dispatch(c):
            r,e=self.e.execute(c); e["bytes"]=999
            return r,e
        r=self.run_m(dispatch)
        self.assertEqual([t["state"] for t in r["tasks"]],["uncertain","uncertain"])
        self.assertIsNone(r["tasks"][0]["receipt"])

    def test_missing_candidate_blocks_exhaustion(self):
        self.search()
        self.run_m(max_steps=1)
        (self.root/"a.txt").unlink()
        r=self.run_m(resume=True)
        self.assertEqual(r["discovery"]["phase"],"blocked")
        self.assertEqual([t["state"] for t in r["tasks"]],["succeeded","failed","succeeded"])

    def test_all_observed_no_match_exhausts(self):
        self.search()
        r=self.run_m()
        self.assertEqual((r["status"],r["discovery"]["phase"]),("closed_incomplete","exhausted"))

    def test_empty_list_is_proven_exhaustion(self):
        self.search()
        for p in self.root.iterdir():p.unlink()
        r=self.run_m()
        self.assertEqual(r["discovery"]["phase"],"exhausted")
        self.assertEqual(r["tasks"][0]["receipt"]["status"],"succeeded")

    def test_seed_failure_is_blocked(self):
        self.search()
        def dispatch(c):
            r,e=self.e.execute(c)
            r.update(status="failed",effect_status="none",verification={"verifier":c["verifier"],"status":"failed","checks":[]})
            return r,None
        r=self.run_m(dispatch)
        self.assertEqual(r["discovery"]["phase"],"blocked")
        self.assertEqual(len(r["tasks"]),1)

    def test_hash_valid_impossible_evidence_uncertain(self):
        self.open()
        def dispatch(c):
            r,e=self.e.execute(c)
            if c["capability"]=="files.stat":
                e["bytes"]=-1
                h=digest(e);r["verification"].update(evidence_sha256=h,checks=[{"predicate_id":c["verifier"],"passed":True,"evidence_ref":"sha256:"+h}])
            return r,e
        r=self.run_m(dispatch)
        self.assertEqual(r["tasks"][0]["state"],"uncertain")
