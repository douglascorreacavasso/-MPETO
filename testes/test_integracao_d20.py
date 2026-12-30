"""D20: aceitação real da cadeia estática e validação de prévia na fronteira."""
import copy,hashlib,json,sqlite3,tempfile,unittest
from pathlib import Path
from unittest.mock import patch
from impeto.core import Impeto
from impeto.portfolio import Portfolio
from impeto.ipc import LocalWorker
from impeto.protocolo import canonical
from impeto.proof import verified_observation

class D20(unittest.TestCase):
    def setUp(self):
        t=tempfile.TemporaryDirectory();self.addCleanup(t.cleanup);self.p=Path(t.name)
        self.root=self.p/"root";self.root.mkdir();self.content=b"alpha beta\nalpha\n"
        (self.root/"a.txt").write_bytes(self.content)
        base=Path(__file__).resolve().parents[1]
        m=json.loads((base/"exemplos/mission.json").read_text());self.m=m
        path={"path":"a.txt"}
        m["criteria"]=[{"predicate_id":pred,"arguments":args} for pred,args in (
            ("files.list.contains_any",{"min_count":1}),
            ("files.sha256.verified",path),
            ("files.sha256.equals",{**path,"sha256":hashlib.sha256(self.content).hexdigest()}),
            ("files.stat.size_is",{**path,"bytes":len(self.content)}),
            ("files.stat.size_at_most",{**path,"max_bytes":len(self.content)}),
            ("files.text_count.at_least",{**path,"needle":"alpha","min_count":2}),
            ("files.line_count.at_least",{**path,"min_lines":2}),
            ("files.word_count.at_least",{**path,"min_words":3}),
            ("files.text_stats.at_least",{**path,"min_lines":2,"min_words":3}))]
        m["allowed_capabilities"]=["files.list","files.sha256","files.stat","files.text_count","files.line_count","files.word_count","files.text_stats"]
        m["budget"]["max_tasks"]=9
        ec=self.p/"e.json";xc=self.p/"x.json"
        ec.write_text(canonical({"mission":m,"db":str(self.p/"e.db"),"root":str(self.root),"strict_static":True}))
        self.e=LocalWorker("executor",base.parent/"EXECUTOR-UNIVERSAL/programa",ec,m)
        xc.write_text(canonical({"mission":m,"db":str(self.p/"x.db"),"catalog":self.e.catalog()}))
        self.x=LocalWorker("exegese",base.parent/"EXEGESE/programa",xc,m)
    def services(self,m):return self.x.translate,self.e.execute,self.e.lookup
    def preview(self):return self.x.preview_objective(self.m,list_first=True)
    def test_wrong_path_rejected_in_preview(self):
        cs=self.preview();c=cs[1];c["inputs"]["path"]="other.txt";c["postconditions"][0]["arguments"]["path"]="other.txt"
        with patch.object(self.x,"call",return_value={"commands":cs}):
            with self.assertRaises(ValueError):self.preview()
    def test_wrong_capability_rejected_in_preview(self):
        cs=self.preview();c=cs[1];c["capability"]="files.stat";c["verifier"]="files.stat.receipt";c["postconditions"][0]["predicate_id"]=c["verifier"]
        with patch.object(self.x,"call",return_value={"commands":cs}):
            with self.assertRaises(ValueError):self.preview()
    def test_wrong_verifier_rejected_in_preview(self):
        cs=self.preview();cs[1]["verifier"]="files.stat.receipt"
        with patch.object(self.x,"call",return_value={"commands":cs}):
            with self.assertRaises(ValueError):self.preview()
    def test_actual_invalid_translation_is_not_deferred(self):
        with self.assertRaisesRegex(ValueError,"worker: invalid"):
            self.x.call("translate",{"task_id":"bad id","instruction":"listar arquivos","depends_on":[]})
    def test_actual_nine_criteria_bounded_resume_no_replay(self):
        self.assertTrue(self.x.diagnose_objective(self.m,list_first=True)["ready"])
        cs=self.preview();self.assertEqual(len(cs),9)
        with self.subTest(stage="gate"):
            i=Impeto(self.p/"i.db")
            try:
                with self.assertRaises(PermissionError):i.register_proposal(self.m,cs)
                key=i.register_proposal(self.m,cs,approved=True)
                port=Portfolio(self.p/"p.db",i)
                try:
                    port.register("p",[self.m],approved=True,policy={"max_steps":9,"weights":[1]})
                    r=port.activate("p","a",self.services,approved=True,tick_limit=9,chunk_ticks=3)
                    self.assertEqual((r["status"],r["activation"]["consumed_ticks"]),("paused",3))
                    self.assertEqual(sum(t["state"]=="succeeded" for t in i.report(key)["tasks"]),3)
                finally:port.close()
            finally:i.close()
        i=Impeto(self.p/"i.db");port=Portfolio(self.p/"p.db",i)
        try:
            with self.assertRaises(PermissionError):port.activate("p","a",self.services,resume=True,tick_limit=9)
            r=port.activate("p","a",self.services,approved=True,resume=True,tick_limit=9,chunk_ticks=6)
            self.assertEqual((r["status"],r["activation"]["consumed_ticks"],r["activation"]["state"]),("completed",9,"closed"))
            report=i.report(key);self.assertEqual([t["state"] for t in report["tasks"]],["succeeded"]*9)
            for command,task in zip(cs,report["tasks"]):
                receipt,evidence=self.e.lookup(command)
                self.assertEqual(task["receipt"],receipt);self.assertTrue(verified_observation(command,receipt,evidence))
            with patch.object(self.x,"translate",side_effect=AssertionError("sem repetição")):
                r2=port.activate("p","a",self.services,approved=True,resume=True,tick_limit=9)
                self.assertEqual(r2["activation"],r["activation"])
            wrong=copy.deepcopy(cs[1]);wrong["inputs"]["path"]="other.txt";wrong["postconditions"][0]["arguments"]["path"]="other.txt"
            with self.assertRaises(PermissionError):self.e.execute(wrong)
            for filename,table in (("e.db","receipts"),("x.db","interpretations"),("i.db","journal")):
                with sqlite3.connect(self.p/filename) as db:self.assertEqual(db.execute("SELECT count(*) FROM "+table).fetchone()[0],9)
            self.assertEqual((self.root/"a.txt").read_bytes(),self.content)
        finally:port.close();i.close()
