"""Corte D2: testes POSIX reais em arquivos temporários; falhas injetadas explícitas."""
import copy
import json
import os
from pathlib import Path
import sqlite3
import subprocess
import sys
import tempfile
import time
import unittest
from impeto.core import Impeto, LeaseBusy, LeaseLost, plan
from impeto.protocolo import canonical
from exegese.core import Interpreter
from executor_universal.core import Executor

ROOT=Path(__file__).resolve().parents[1]

def mission():
    m=json.loads((ROOT/"exemplos/mission.json").read_text())
    m["allowed_capabilities"]=["files.list","files.stat","files.sha256"]
    m["criteria"]=[{"predicate_id":"files.list.contains_any","arguments":{"min_count":1}},
                   {"predicate_id":"files.stat.size_is","arguments":{"path":"a.txt","bytes":5}},
                   {"predicate_id":"files.sha256.verified","arguments":{"path":"b.txt"}}]
    return m

class D2(unittest.TestCase):
    def setUp(self):
        t=tempfile.TemporaryDirectory(); self.addCleanup(t.cleanup)
        self.base=Path(t.name); self.root=self.base/"root"; self.root.mkdir()
        (self.root/"a.txt").write_bytes(b"alpha"); (self.root/"b.txt").write_bytes(b"beta")
        self.m=mission()
        self.i=Impeto(self.base/"i.db")
        self.e=Executor(self.base/"e.db",self.root,self.m)
        self.x=Interpreter(self.base/"x.db",executor_catalog=self.e.catalog())
        self.addCleanup(lambda:self.i.close()); self.addCleanup(lambda:self.e.close()); self.addCleanup(lambda:self.x.close())
    def run_mission(self,**kw):
        return self.i.run(self.m,self.x.translate,self.e.execute,lookup=self.e.lookup,**kw)
    def test_dag_priority_real_mission(self):
        order=[]
        def dispatch(c):
            order.append(c["task_id"]); return self.e.execute(c)
        r=self.i.run(self.m,self.x.translate,dispatch,dependencies={"task-002":["task-001"]},
                     priorities={"task-002":100,"task-003":10})
        self.assertEqual(order,["task-003","task-001","task-002"])
        self.assertEqual(r["status"],"completed")
        self.assertEqual([t["attempts"] for t in r["tasks"]],[1,1,1])
    def test_cycle_refused(self):
        with self.assertRaises(ValueError):
            self.run_mission(dependencies={"task-001":["task-002"],"task-002":["task-001"]})
        self.assertEqual(self.e.db.execute("SELECT count(*) FROM receipts").fetchone()[0],0)
        self.assertEqual(self.i.db.execute("SELECT count(*) FROM missions").fetchone()[0],0)
    def test_unknown_dep_and_priority(self):
        for kw in ({"dependencies":{"task-001":["no-such"]}},{"priorities":{"task-003":101}}):
            with self.subTest(kw=kw), self.assertRaises(ValueError): plan(self.m,**kw)
    def test_failed_criterion_blocks_dependents_not_independent(self):
        (self.root/"a.txt").write_bytes(b"wrong size")
        r=self.run_mission(dependencies={"task-001":["task-002"]})
        self.assertEqual([t["state"] for t in r["tasks"]],["blocked","failed","succeeded"])
        self.assertEqual(self.e.db.execute("SELECT count(*) FROM receipts").fetchone()[0],2)
    def test_layout_immutable_and_resume(self):
        self.run_mission(max_steps=1,dependencies={"task-002":["task-001"]},priorities={"task-003":9})
        with self.assertRaises(ValueError): self.run_mission(resume=True,dependencies={})
        self.assertEqual(self.run_mission(resume=True)["status"],"completed")
    def test_lost_receipt_reconciled(self):
        calls=[]
        def dispatch(c):
            out=self.e.execute(c); calls.append(c["task_id"])
            if c["task_id"]=="task-001": raise ConnectionError("resposta perdida (injetado)")
            return out
        r=self.i.run(self.m,self.x.translate,dispatch,lookup=self.e.lookup)
        self.assertEqual(r["status"],"completed")
        self.assertEqual(calls,["task-001","task-002","task-003"])
        self.assertEqual(r["tasks"][0]["attempts"],1)
    def test_retry_before_effect_bounded(self):
        calls=[]
        def dispatch(c):
            calls.append(c["task_id"])
            if c["task_id"]=="task-001" and calls.count("task-001")==1:
                raise ConnectionError("antes da ação (injetado)")
            return self.e.execute(c)
        r=self.i.run(self.m,self.x.translate,dispatch,lookup=self.e.lookup)
        self.assertEqual(r["status"],"completed"); self.assertEqual(r["tasks"][0]["attempts"],2)
        self.assertEqual(self.e.db.execute("SELECT count(*) FROM receipts").fetchone()[0],3)
    def test_exhaustion_not_success(self):
        def dispatch(c):
            if c["task_id"]=="task-001": raise TimeoutError("sem recibo")
            return self.e.execute(c)
        r=self.i.run(self.m,self.x.translate,dispatch,lookup=self.e.lookup,dependencies={"task-002":["task-001"]})
        self.assertEqual([t["state"] for t in r["tasks"]],["uncertain","blocked","succeeded"])
        self.assertEqual(r["tasks"][0]["attempts"],2)
    def test_parallel_runner_refused(self):
        other=Impeto(self.base/"i.db"); self.addCleanup(other.close)
        def dispatch(c):
            with self.assertRaises(LeaseBusy):
                other.run(self.m,self.x.translate,self.e.execute,resume=True)
            return self.e.execute(c)
        r=self.i.run(self.m,self.x.translate,dispatch,lookup=self.e.lookup)
        self.assertEqual(r["status"],"completed")
    def test_cancel_between_tasks(self):
        key=self.i.register(self.m)
        self.run_mission(max_steps=1)
        self.i.cancel(key)
        r=self.run_mission(resume=True)
        self.assertEqual(r["status"],"cancelled")
        self.assertEqual([t["state"] for t in r["tasks"]],["succeeded","cancelled","cancelled"])
    def test_expired_lease_cannot_commit(self):
        key=self.i.register(self.m)
        def dispatch(c):
            result=self.e.execute(c)
            # Simulação de prazo expirado na fixture do banco.
            with self.i.db: self.i.db.execute("UPDATE controls SET expires=? WHERE mission=?",(time.time()-1,key))
            return result
        with self.assertRaises(LeaseLost): self.i.run(self.m,self.x.translate,dispatch,lookup=self.e.lookup)
        self.assertEqual(self.i.report(key)["tasks"][0]["state"],"dispatching")
        self.assertEqual(self.run_mission(resume=True)["status"],"completed")
    def crash_trial(self, after):
        # Subprocesso realmente termina com os._exit no limite de despacho/recibo.
        (self.base/"mission.json").write_text(json.dumps(self.m))
        script="""
import json, os, sys
from pathlib import Path
from impeto.core import Impeto
from exegese.core import Interpreter
from executor_universal.core import Executor
base=Path(sys.argv[1]); after=sys.argv[2]=='after'
m=json.loads((base/'mission.json').read_text())
i=Impeto(base/'i.db'); x=Interpreter(base/'x.db'); e=Executor(base/'e.db',base/'root',m)
def dispatch(c):
    if after: e.execute(c)
    os._exit(73)
i.run(m,x.translate,dispatch)
"""
        proc=subprocess.run([sys.executable,"-c",script,str(self.base),"after" if after else "before"],timeout=15)
        self.assertEqual(proc.returncode,73)
        key=self.i.register(self.m)
        self.assertEqual(self.i.report(key)["tasks"][0]["state"],"dispatching")
        with self.assertRaises(LeaseBusy): self.run_mission(resume=True)
        # Sem esperar 60s: avançar somente o prazo do lease de fixture.
        with self.i.db: self.i.db.execute("UPDATE controls SET expires=? WHERE mission=?",(time.time()-1,key))
        count=self.e.db.execute("SELECT count(*) FROM receipts").fetchone()[0]
        self.assertEqual(count,1 if after else 0)
        r=self.run_mission(resume=True)
        self.assertEqual(r["status"],"completed")
        self.assertEqual(r["tasks"][0]["attempts"],1 if after else 2)
        self.assertEqual(self.e.db.execute("SELECT count(*) FROM receipts").fetchone()[0],3)
    def test_real_crash_before_receipt(self): self.crash_trial(False)
    def test_real_crash_after_receipt(self): self.crash_trial(True)
    def test_migrate_d1_task_body(self):
        key=self.i.register(self.m)
        # Fixture fiel ao corpo D1, sem opções de DAG nem journal.
        with self.i.db:
            for tid,body in self.i.db.execute("SELECT id,body FROM tasks WHERE mission=?", (key,)).fetchall():
                t=json.loads(body); t.pop("priority"); t.pop("depends_on")
                self.i.db.execute("UPDATE tasks SET body=? WHERE mission=? AND id=?",(canonical(t),key,tid))
            self.i.db.execute("DELETE FROM journal WHERE mission=?", (key,))
        self.assertEqual(self.run_mission()["status"],"completed")
    def test_interpreter_command_mismatch(self):
        def translate(*args):
            c=self.x.translate(*args)
            c["verifier"]="wrong"
            return c
        r=self.i.run(self.m,translate,self.e.execute)
        self.assertEqual(r["status"],"closed_incomplete")
        self.assertEqual(self.e.db.execute("SELECT count(*) FROM receipts").fetchone()[0],0)

if __name__=="__main__": unittest.main(verbosity=2)
