"""Executar com os três repos candidatos irmãos e PYTHONPATH configurado."""
import copy
import hashlib
import json
import os
from pathlib import Path
import tempfile
import unittest
from impeto.core import Impeto, plan, verified
from exegese.core import Interpreter, interpret
from executor_universal.core import Executor

def mission():
    m=json.loads((Path(__file__).resolve().parents[1]/"exemplos/mission.json").read_text())
    m["allowed_capabilities"]=["files.list","files.sha256"]
    m["criteria"]=[{"predicate_id":"files.list.contains_any","arguments":{"min_count":1}},
                   {"predicate_id":"files.sha256.verified","arguments":{"path":"a.txt"}},
                   {"predicate_id":"files.sha256.verified","arguments":{"path":"b.txt"}}]
    return m

class Integrated(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.base=Path(self.tmp.name)
        self.root=self.base/"workspace"; self.root.mkdir()
        (self.root/"a.txt").write_bytes(b"alpha")
        (self.root/"b.txt").write_bytes(b"beta")
        self.m=mission()
        self.i=Impeto(self.base/"impeto.sqlite")
        self.x=Interpreter(self.base/"exegese.sqlite")
        self.e=Executor(self.base/"executor.sqlite",self.root,self.m)
        self.addCleanup(lambda: self.i.close())
        self.addCleanup(lambda: self.x.close())
        self.addCleanup(lambda: self.e.close())
    def run_mission(self, **kw):
        return self.i.run(self.m,self.x.translate,self.e.execute,**kw)
    def test_one_start_three_real_tasks(self):
        r=self.run_mission()
        self.assertEqual(r["status"],"completed")
        self.assertEqual([t["state"] for t in r["tasks"]],["succeeded"]*3)
        c=interpret(self.m,"task-002","calcular sha256 de a.txt")
        rec,ev=self.e.execute(c)
        self.assertEqual(ev["sha256"],hashlib.sha256(b"alpha").hexdigest())
        self.assertFalse(rec["fixture"])
        self.assertEqual(self.e.db.execute("SELECT count(*) FROM receipts").fetchone()[0],3)
        self.assertEqual(self.run_mission(),r)
        self.assertEqual((self.root/"a.txt").read_bytes(),b"alpha")
        self.assertEqual((self.root/"b.txt").read_bytes(),b"beta")
    def test_checkpoint_reopen_all_databases(self):
        r=self.run_mission(max_steps=1); self.assertEqual(r["status"],"paused")
        self.i.close(); self.x.close(); self.e.close()
        self.i=Impeto(self.base/"impeto.sqlite")
        self.x=Interpreter(self.base/"exegese.sqlite")
        self.e=Executor(self.base/"executor.sqlite",self.root,self.m)
        with self.assertRaises(PermissionError): self.run_mission()
        r=self.run_mission(resume=True)
        self.assertEqual(r["status"],"completed")
        self.assertEqual(self.e.db.execute("SELECT count(*) FROM receipts").fetchone()[0],3)
    def test_failure_independent_continues(self):
        (self.root/"a.txt").unlink()
        r=self.run_mission()
        self.assertEqual(r["status"],"closed_incomplete")
        self.assertEqual([t["state"] for t in r["tasks"]],["succeeded","failed","succeeded"])
    def test_false_receipt_does_not_finish(self):
        def forged(c):
            r,e=self.e.execute(c)
            r["fixture"]=True
            return r,e
        r=self.i.run(self.m,self.x.translate,forged)
        self.assertEqual(r["status"],"closed_incomplete")
    def test_evidence_tampering(self):
        def tampered(c):
            r,e=self.e.execute(c)
            return r,{"entries":["inventado"]}
        self.assertEqual(self.i.run(self.m,self.x.translate,tampered)["status"],"closed_incomplete")
    def test_wrong_scope_rejected(self):
        c=interpret(self.m,"t","listar arquivos")
        c["scope"]["project_id"]="outro"
        with self.assertRaises(PermissionError): self.e.execute(c)
    def test_traversal_and_unsupported(self):
        for s in ["calcular sha256 de ../a.txt","executar rm","listar arquivos; shell"]:
            with self.assertRaises(ValueError): interpret(self.m,"t",s)
        c=interpret(self.m,"t","calcular sha256 de a.txt")
        c["inputs"]["path"]="../secret"
        with self.assertRaises(PermissionError): self.e.execute(c)
    def test_symlink_rejected(self):
        os.symlink(self.base/"private",self.root/"link.txt")
        (self.base/"private").write_bytes(b"isolado")
        c=interpret(self.m,"t","calcular sha256 de link.txt")
        r,e=self.e.execute(c)
        self.assertEqual(r["status"],"failed"); self.assertIsNone(e)
    def test_idempotency_collision(self):
        c=interpret(self.m,"t","listar arquivos")
        a=self.e.execute(c)
        self.assertEqual(self.e.execute(c),a)
        c["command_id"]="other"
        with self.assertRaises(ValueError): self.e.execute(c)
    def test_exegese_conflict(self):
        self.x.translate(self.m,"t","listar arquivos")
        with self.assertRaises(ValueError): self.x.translate(self.m,"t","calcular sha256 de a.txt")
    def test_mission_budget(self):
        m=copy.deepcopy(self.m); m["budget"]["max_tasks"]=2
        with self.assertRaises(ValueError): plan(m)
    def test_unreachable_criterion(self):
        self.m["criteria"][0]["arguments"]["min_count"]=3
        self.e.close()
        self.e=Executor(self.base/"executor-unreachable.sqlite",self.root,self.m)
        r=self.run_mission()
        self.assertEqual([t["state"] for t in r["tasks"]],["failed","succeeded","succeeded"])
    def test_invalid_verifier(self):
        c=interpret(self.m,"t","listar arquivos")
        c["verifier"]="fake"
        with self.assertRaises(PermissionError): self.e.execute(c)
    def test_no_authorization_inference(self):
        m=copy.deepcopy(self.m); m["allowed_capabilities"]=["files.list"]
        with self.assertRaises(PermissionError): interpret(m,"t","calcular sha256 de a.txt")
    def test_hardlink_rejected(self):
        os.link(self.root/"a.txt",self.root/"link.txt")
        c=interpret(self.m,"t","calcular sha256 de link.txt")
        self.assertEqual(self.e.execute(c)[0]["status"],"failed")

if __name__=="__main__": unittest.main(verbosity=2)
