import copy,json,sqlite3,tempfile,unittest
from pathlib import Path
from impeto.core import Impeto,plan
from impeto.experience import ExperienceBook
from impeto.ipc import LocalWorker
from impeto.protocolo import canonical
from exegese.core import Interpreter
from exegese.learning import LearningInterpreter
from executor_universal.experience import OperationalExecutor

HERE=Path(__file__).resolve().parents[1];PEERS=HERE.parent
def mission():
    m=json.loads((HERE/"exemplos/mission.json").read_text())
    m["allowed_capabilities"]=["files.list","files.text_count"]
    m["criteria"]=[{"predicate_id":"files.locate_text","arguments":{"needle":"alvo","min_count":2,"max_candidates":3}}]
    m["budget"]["max_tasks"]=4
    return m

class D5(unittest.TestCase):
    def setUp(self):
        t=tempfile.TemporaryDirectory();self.addCleanup(t.cleanup)
        self.p=Path(t.name);self.root=self.p/"root";self.root.mkdir()
        (self.root/"a.txt").write_text("alvo",encoding="utf-8")
        (self.root/"b.txt").write_text("alvo alvo",encoding="utf-8")
        (self.root/"c.txt").write_text("nada",encoding="utf-8")
        self.m=mission();self.i=Impeto(self.p/"i.db");self.b=ExperienceBook(self.p/"experience.db")
        self.addCleanup(lambda:self.i.close());self.addCleanup(lambda:self.b.close())
    def run_m(self,m,suffix,**kw):
        econf=self.p/f"e-{suffix}.json";xconf=self.p/f"x-{suffix}.json";edb=self.p/f"e-{suffix}.db"
        econf.write_text(canonical({"mission":m,"db":str(edb),"root":str(self.root),"learning_db":str(self.p/"operational.db")}))
        e=LocalWorker("executor",PEERS/"EXECUTOR-UNIVERSAL/programa",econf,m)
        xconf.write_text(canonical({"mission":m,"db":str(self.p/f"x-{suffix}.db"),"catalog":e.catalog(),"learning_db":str(self.p/"aliases.db")}))
        x=LocalWorker("exegese",PEERS/"EXEGESE/programa",xconf,m)
        r=self.b.run(self.i,m,x.translate,e.execute,lookup=e.lookup,**kw)
        with sqlite3.connect(edb) as db:count=db.execute("SELECT count(*) FROM receipts").fetchone()[0]
        return r,count
    def test_actual_text_discovery_and_learning(self):
        r,n=self.run_m(self.m,"one")
        self.assertEqual((r["status"],r["discovery"]["found_path"],n),("completed","b.txt",3))
        m=copy.deepcopy(self.m);m["mission_id"]="second-text"
        r,n=self.run_m(m,"two")
        self.assertEqual((r["discovery"]["found_path"],n,r["experience"]["ranking_source"]),("b.txt",2,"experience"))
        with sqlite3.connect(self.p/"operational.db") as db:self.assertEqual(db.execute("SELECT count(*) FROM observations").fetchone()[0],5)
    def test_text_no_match_not_success(self):
        (self.root/"b.txt").write_text("não")
        r,n=self.run_m(self.m,"unmatched")
        self.assertEqual((r["status"],n),("closed_incomplete",4))
        self.assertIsNone(r["discovery"]["found_path"])
        self.assertEqual(r["experience"]["feedback_added"],3)
    def test_text_policy_forbidden_needle(self):
        for key,val in (("needle",""),("min_count",0),("max_candidates",99)):
            m=copy.deepcopy(self.m);m["criteria"][0]["arguments"][key]=val
            with self.subTest(key=key),self.assertRaises(ValueError):plan(m)
    def test_goal_isolation_text(self):
        self.run_m(self.m,"one")
        m=copy.deepcopy(self.m);m["criteria"][0]["arguments"]["min_count"]=3
        self.assertEqual(self.b.propose(m,["a.txt","b.txt"])[1],"deterministic")
    def test_alias_through_real_worker(self):
        m=copy.deepcopy(self.m);m["criteria"]=[{"predicate_id":"files.list.contains_any","arguments":{"min_count":1}}]
        m["allowed_capabilities"]=["files.list"]
        e=OperationalExecutor(self.p/"e.db",self.root,m,self.p/"operations.db");self.addCleanup(e.close)
        a=LearningInterpreter(self.p/"x.db",self.p/"alias.db",executor_catalog=e.catalog());self.addCleanup(a.close)
        c=a.translate(m,"t","listar arquivos");r,ev=e.execute(c)
        a.teach(m,"faça inventário","listar arquivos",c,r,ev,confirmed=True)
        conf=self.p/"xc.json";conf.write_text(canonical({"mission":m,"db":str(self.p/"x.db"),"catalog":e.catalog(),"learning_db":str(self.p/"alias.db")}))
        x=LocalWorker("exegese",PEERS/"EXEGESE/programa",conf,m)
        self.assertEqual(x.translate(m,"t2","faça inventário")["capability"],"files.list")

if __name__=="__main__":unittest.main(verbosity=2)
