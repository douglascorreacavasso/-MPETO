"""Prova integrada D4: subprocessos reais, dados temporários e aprendizado tabular."""
import copy
import hashlib
import json
from pathlib import Path
import sqlite3
import tempfile
import unittest
from impeto.core import Impeto
from impeto.experience import ExperienceBook,partition,mission_key
from impeto.ipc import LocalWorker
from impeto.protocolo import canonical,digest
from impeto.wire import proposal_response,proposal_request,accepted_ranking,load,MAX_WIRE
from exegese.core import Interpreter
from executor_universal.core import Executor

ROOT=Path(__file__).resolve().parents[1]
PEERS=ROOT.parent

def mission():
    m=json.loads((ROOT/"exemplos/mission.json").read_text())
    m["allowed_capabilities"]=["files.list","files.sha256"]
    m["budget"]["max_tasks"]=4
    m["criteria"]=[{"predicate_id":"files.locate_sha256","arguments":{"sha256":hashlib.sha256(b"target").hexdigest(),"max_candidates":3}}]
    return m

class D4(unittest.TestCase):
    def setUp(self):
        t=tempfile.TemporaryDirectory();self.addCleanup(t.cleanup)
        self.path=Path(t.name);self.root=self.path/"root";self.root.mkdir()
        (self.root/"a.txt").write_bytes(b"wrong");(self.root/"b.txt").write_bytes(b"target");(self.root/"c.txt").write_bytes(b"other")
        self.i=Impeto(self.path/"i.db");self.b=ExperienceBook(self.path/"experience.db")
        self.addCleanup(lambda:self.i.close());self.addCleanup(lambda:self.b.close())
        self.m=mission()

    def peers(self,m,suffix):
        # Config local do operador, independente do conteúdo do envelope.
        epath=self.path/(suffix+"-e.db");xpath=self.path/(suffix+"-x.db")
        ec=self.path/(suffix+"-e.json");xc=self.path/(suffix+"-x.json")
        ec.write_text(canonical({"mission":m,"db":str(epath),"root":str(self.root)}))
        e=LocalWorker("executor",PEERS/"EXECUTOR-UNIVERSAL/programa",ec,m)
        # Usar somente campos de configuração esperados, sem inferir autorização.
        xc.write_text(canonical({"mission":m,"db":str(xpath),"catalog":e.catalog()}))
        x=LocalWorker("exegese",PEERS/"EXEGESE/programa",xc,m)
        return x,e,epath,xpath

    def run_m(self,m,suffix,**kw):
        x,e,epath,xpath=self.peers(m,suffix)
        r=self.b.run(self.i,m,x.translate,e.execute,lookup=e.lookup,**kw)
        with sqlite3.connect(epath) as db: count=db.execute("SELECT count(*) FROM receipts").fetchone()[0]
        return r,count,epath,xpath

    def test_real_workers_single_activation(self):
        r,count,epath,xpath=self.run_m(self.m,"one")
        self.assertEqual(r["status"],"completed")
        self.assertEqual(r["discovery"]["found_path"],"b.txt")
        self.assertEqual(count,3)
        self.assertEqual(r["experience"],{"feedback_added":2,"ranking_source":"deterministic"})
        with sqlite3.connect(xpath) as db:self.assertEqual(db.execute("SELECT count(*) FROM interpretations").fetchone()[0],3)
        # Bancos diferentes, sem tabela de outro módulo.
        for path,own,other in ((epath,"receipts","feedback"),(xpath,"interpretations","tasks"),(self.path/"experience.db","feedback","receipts")):
            with sqlite3.connect(path) as db:
                names={r[0] for r in db.execute("SELECT name FROM sqlite_master WHERE type='table'")}
                self.assertIn(own,names);self.assertNotIn(other,names)

    def test_learn_second_mission_and_persist(self):
        r,first,_,_=self.run_m(self.m,"one")
        self.b.close();self.b=ExperienceBook(self.path/"experience.db")
        m=copy.deepcopy(self.m);m["mission_id"]="second"
        r,second,_,_=self.run_m(m,"two")
        self.assertEqual((first,second),(3,2))
        self.assertEqual(r["experience"]["ranking_source"],"experience")
        self.assertEqual(r["discovery"]["found_path"],"b.txt")
        self.assertEqual(self.b.db.execute("SELECT count(*) FROM feedback").fetchone()[0],3)
    def test_revalidate_changed_target(self):
        self.run_m(self.m,"one")
        (self.root/"b.txt").write_bytes(b"changed");(self.root/"c.txt").write_bytes(b"target")
        m=copy.deepcopy(self.m);m["mission_id"]="changed"
        r,n,_,_=self.run_m(m,"two")
        self.assertEqual(r["status"],"completed")
        self.assertEqual(r["discovery"]["found_path"],"c.txt")
        self.assertEqual(n,3)
    def test_scope_partition(self):
        self.run_m(self.m,"one")
        for field in ("receptor_id","project_id","scope_ref"):
            m=copy.deepcopy(self.m);m["scope"][field]="other"
            self.assertNotEqual(partition(m),partition(self.m))
            ranks,src=self.b.propose(m,["a.txt","b.txt"])
            self.assertEqual((ranks,src),(["a.txt","b.txt"],"deterministic"))
    def test_goal_partition(self):
        self.run_m(self.m,"one")
        m=copy.deepcopy(self.m);m["criteria"][0]["arguments"]["sha256"]="f"*64
        self.assertEqual(self.b.propose(m,["a.txt","b.txt"]),(["a.txt","b.txt"],"deterministic"))
    def test_feedback_duplicate_replay(self):
        r,n,_,_=self.run_m(self.m,"one")
        self.assertEqual(self.b.capture(self.i,self.m),0)
        self.assertEqual(self.b.db.execute("SELECT count(*) FROM feedback").fetchone()[0],2)
    def test_tampered_evidence_not_learned(self):
        x,e=Interpreter(self.path/"x.db"),Executor(self.path/"e.db",self.root,self.m)
        self.addCleanup(x.close);self.addCleanup(e.close)
        self.i.run(self.m,x.translate,e.execute,lookup=e.lookup)
        key=mission_key(self.m)
        with self.i.db:
            self.i.db.execute("UPDATE journal SET evidence=? WHERE mission=? AND task='task-003'",(canonical({"path":"b.txt","sha256":"0"*64,"bytes":6}),key))
        self.assertEqual(self.b.capture(self.i,self.m),1)
        self.assertEqual(self.b.stats(self.m,["b.txt"])["b.txt"],(0,0))
    def test_external_proposal_typed(self):
        def provider(req):return proposal_response(req,["b.txt","a.txt","c.txt"])
        r,n,_,_=self.run_m(self.m,"one",provider=provider)
        self.assertEqual((r["experience"]["ranking_source"],n),("provider",2))
        self.assertEqual(r["discovery"]["found_path"],"b.txt")
    def test_external_proposal_invalid(self):
        def provider(req):return proposal_response(req,["outside.txt","a.txt","c.txt"])
        r,n,_,_=self.run_m(self.m,"one",provider=provider)
        self.assertEqual((r["experience"]["ranking_source"],n),("provider_rejected",3))
    def test_client_reject_mission_mismatch(self):
        x,e,_,_=self.peers(self.m,"one")
        m=copy.deepcopy(self.m);m["mission_id"]="fake"
        with self.assertRaises(PermissionError): x.translate(m,"t","listar arquivos")
        rogue=LocalWorker("executor",PEERS/"EXECUTOR-UNIVERSAL/programa",e.config,m)
        with self.assertRaises(PermissionError): rogue.catalog()
    def test_actual_worker_reconciliation(self):
        x,e,epath,_=self.peers(self.m,"one")
        def dispatch(cmd):
            out=e.execute(cmd)
            if cmd["task_id"]=="task-001":raise ConnectionError("recibo perdido injetado")
            return out
        r=self.b.run(self.i,self.m,x.translate,dispatch,lookup=e.lookup)
        self.assertEqual(r["status"],"completed")
        self.assertEqual(r["tasks"][0]["attempts"],1)
        with sqlite3.connect(epath) as db:self.assertEqual(db.execute("SELECT count(*) FROM receipts").fetchone()[0],3)
    def test_malformed_proposal_cross_request(self):
        q=proposal_request(self.m,self.m["criteria"][0]["arguments"]["sha256"],["a.txt","b.txt"])
        r=proposal_response(q,["b.txt","a.txt"])
        other=proposal_request(self.m,q["goal_sha256"],q["candidates"])
        with self.assertRaises(ValueError):accepted_ranking(other,r)
    def test_msg_limits(self):
        with self.assertRaises(ValueError):load(b" "* (MAX_WIRE+1))
    def test_contract_identical_all_repos(self):
        paths=[d/"contratos/wire.schema.json" for d in (ROOT,PEERS/"EXEGESE",PEERS/"EXECUTOR-UNIVERSAL")]
        self.assertEqual(len({p.read_bytes() for p in paths}),1)
        for p in paths:
            manifest=json.loads((p.parent/"MANIFEST-D4.json").read_text())
            self.assertEqual(manifest["sha256"][p.name],hashlib.sha256(p.read_bytes()).hexdigest())

if __name__=="__main__":unittest.main(verbosity=2)
