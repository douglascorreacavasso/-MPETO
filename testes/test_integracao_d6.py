import copy,json,sqlite3,tempfile,threading,unittest
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
from pathlib import Path
from impeto.core import Impeto,plan
from impeto.experience import ExperienceBook
from impeto.ipc import LocalWorker
from impeto.cain import CainProvider
from impeto.protocolo import canonical
from impeto.wire import proposal_request
from impeto.discovery import search_spec
ROOT=Path(__file__).resolve().parents[1];PEERS=ROOT.parent
class D6(unittest.TestCase):
    def setUp(self):
        t=tempfile.TemporaryDirectory();self.addCleanup(t.cleanup);self.p=Path(t.name)
        self.root=self.p/"root";self.root.mkdir()
        for n,s in [("a.txt","one"),("b.txt","one\ntwo\n"),("c.txt","one\ntwo\nthree\n"),("d.txt","four")]:
            (self.root/n).write_text(s)
        self.m=json.loads((ROOT/"exemplos/mission.json").read_text())
        self.m["allowed_capabilities"]=["files.list","files.line_count"]
        self.m["criteria"]=[{"predicate_id":"files.locate_lines","arguments":{"min_lines":3,"max_candidates":4,"wave_size":1}}]
        self.m["budget"]["max_tasks"]=5
        self.i=Impeto(self.p/"i.db");self.addCleanup(lambda:self.i.close())
        self.b=ExperienceBook(self.p/"b.db");self.addCleanup(self.b.close)
    def workers(self,m,tag):
        econf=self.p/f"e-{tag}.json";xconf=self.p/f"x-{tag}.json";edb=self.p/f"e-{tag}.db"
        econf.write_text(canonical({"mission":m,"db":str(edb),"root":str(self.root)}))
        e=LocalWorker("executor",PEERS/"EXECUTOR-UNIVERSAL/programa",econf,m)
        xconf.write_text(canonical({"mission":m,"db":str(self.p/f"x-{tag}.db"),"catalog":e.catalog()}))
        x=LocalWorker("exegese",PEERS/"EXEGESE/programa",xconf,m)
        return x,e,edb
    def test_wave_replans_and_learns_actual_workers(self):
        x,e,db=self.workers(self.m,"a")
        r=self.b.run(self.i,self.m,x.translate,e.execute,lookup=e.lookup)
        self.assertEqual((r["status"],r["discovery"]["found_path"],r["discovery"]["materialized"],len(r["tasks"])),("completed","c.txt",3,4))
        self.assertEqual(r["experience"]["feedback_added"],3)
        m=copy.deepcopy(self.m);m["mission_id"]="next"
        x,e,db=self.workers(m,"b")
        r=self.b.run(self.i,m,x.translate,e.execute,lookup=e.lookup)
        self.assertEqual((r["status"],r["discovery"]["materialized"],len(r["tasks"])),("completed",1,2))
    def test_wave_resume_no_duplicate(self):
        x,e,db=self.workers(self.m,"a")
        r=self.i.run(self.m,x.translate,e.execute,lookup=e.lookup,max_steps=2)
        self.assertEqual((r["status"],r["discovery"]["materialized"]),("paused",2))
        self.i.close();self.i=Impeto(self.p/"i.db")
        r=self.i.run(self.m,x.translate,e.execute,lookup=e.lookup,resume=True)
        with sqlite3.connect(db) as con:n=con.execute("SELECT count(*) FROM receipts").fetchone()[0]
        self.assertEqual((r["status"],n,len(r["tasks"])),("completed",4,4))
    def test_failed_binary_replan(self):
        (self.root/"a.txt").write_bytes(b"\xff")
        x,e,_=self.workers(self.m,"a")
        r=self.i.run(self.m,x.translate,e.execute,lookup=e.lookup)
        self.assertEqual((r["status"],r["tasks"][1]["state"],r["discovery"]["found_path"]),("completed","failed","c.txt"))
    def test_budget_exhaustion_and_cancel(self):
        self.m["criteria"][0]["arguments"]["max_candidates"]=2
        x,e,_=self.workers(self.m,"a")
        r=self.i.run(self.m,x.translate,e.execute,lookup=e.lookup)
        self.assertEqual((r["status"],r["discovery"]["materialized"]),("closed_incomplete",2))
        m=copy.deepcopy(self.m);m["mission_id"]="cancel"
        x,e,_=self.workers(m,"b");key=self.i.register(m)
        self.i.cancel(key)
        self.assertEqual(self.i.run(m,x.translate,e.execute,lookup=e.lookup)["status"],"cancelled")
    def test_sequence_worker_no_execution(self):
        x,e,db=self.workers(self.m,"a")
        cmds=x.preview_sequence(self.m,["a","b"],"listar arquivos; contar linhas de c.txt")
        self.assertEqual([c["capability"] for c in cmds],["files.list","files.line_count"])
        with sqlite3.connect(db) as con:self.assertEqual(con.execute("SELECT count(*) FROM receipts").fetchone()[0],0)
        with self.assertRaises(ValueError):x.preview_sequence(self.m,["a","b"],"listar arquivos; coisa ambígua")
    def test_cain_http_contract_double_and_fallback(self):
        # HTTP local double: reproduz apenas o contrato lido no CAIN, sem Ollama.
        seen=[];instance="a"*32
        class Handler(BaseHTTPRequestHandler):
            answer="[2, 0, 1, 3]"
            def log_message(self,*args):pass
            def reply(self,v):
                d=json.dumps(v).encode();self.send_response(200);self.send_header("Content-Length",str(len(d)));self.end_headers();self.wfile.write(d)
            def do_GET(self):
                seen.append(self.path);self.reply({"service":"CAIN_Lab","instance":instance})
            def do_POST(self):
                p=json.loads(self.rfile.read(int(self.headers["Content-Length"])))
                seen.append((self.path,p));self.reply({"reply":Handler.answer})
        server=ThreadingHTTPServer(("127.0.0.1",0),Handler)
        th=threading.Thread(target=server.serve_forever,daemon=True);th.start()
        def stop():server.shutdown();server.server_close();th.join(2)
        self.addCleanup(stop)
        provider=CainProvider(server.server_port,instance,"test-local",enabled=True)
        x,e,_=self.workers(self.m,"a")
        r=self.b.run(self.i,self.m,x.translate,e.execute,lookup=e.lookup,provider=provider)
        self.assertEqual((r["experience"]["ranking_source"],r["discovery"]["found_path"],len(r["tasks"])),("provider","c.txt",2))
        self.assertEqual(seen[0],"/api/health")
        self.assertEqual(set(seen[1][1]["context"]),{"goal_sha256","candidates"})
        Handler.answer="[0,0,0,0]"
        m=copy.deepcopy(self.m);m["criteria"][0]["arguments"]["min_lines"]=5
        self.assertEqual(self.b.propose(m,["a.txt","b.txt","c.txt","d.txt"],provider)[1],"provider_rejected")
        with self.assertRaises(PermissionError):CainProvider(server.server_port,instance,"test-local")
        bad=CainProvider(server.server_port,"b"*32,"test-local",enabled=True)
        self.assertEqual(self.b.propose(m,["a.txt","b.txt"],bad)[1],"provider_rejected")
