import copy,json,os,subprocess,sys,threading,unittest
from pathlib import Path
from impeto.core import LeaseBusy
from impeto.service_panel import ServicePanel
import test_integracao_d12 as prior
ROOT=Path(__file__).resolve().parents[1]
CHILD="""import os,sys
from pathlib import Path
from impeto.core import Impeto
from impeto.portfolio import Portfolio
from impeto.events import EventSupervisor
from impeto.local_service import LocalEventService
p=Path(sys.argv[1]);s=LocalEventService(p/"service.db","s")
def factory():
    i=Impeto(p/"i.db");q=Portfolio(p/"port.db",i)
    def fail(m):os._exit(71)
    return EventSupervisor(q),fail,lambda:(q.close(),i.close())
s.start(factory,approved=True);s.join(15);sys.exit(99)
"""
class D13(unittest.TestCase):
    setUp=prior.D12.setUp
    workers=prior.D12.workers
    services=prior.D12.services
    count=prior.D12.count
    register=prior.D12.register
    policy=prior.D12.policy
    arm=prior.D12.arm
    signal=prior.D12.signal
    service=prior.D12.service
    factory=prior.D12.factory
    def panel(self):return ServicePanel(self.p/"service.db","s")
    def test_panel_snapshot_read_only_and_budget(self):
        e,s=self.service(signal=False);p=self.panel();r=p.snapshot(e)
        self.assertEqual((r["state"],r["remaining_polls"],r["portfolio_observation"]["reserved_steps"],r["recent_controls"]),("configured",10,0,[]))
        with self.assertRaises(FileNotFoundError):ServicePanel(self.p/"absent.db","s")
        self.assertFalse((self.p/"absent.db").exists())
        self.assertEqual(s.report()["polls"],0)
    def test_panel_control_stop_and_stale_generation(self):
        e,s=self.service(interval_ms=20);self.workers(self.m);entered=threading.Event();release=threading.Event()
        def control(m):
            entered.set()
            if not release.wait(10):raise RuntimeError("timeout")
            return self.services(m)
        s.start(lambda:self.factory(control),approved=True)
        try:
            self.assertTrue(entered.wait(10));p=self.panel();v=p.snapshot(e)["revision"]
            with self.assertRaises(PermissionError):p.control("stop",v)
            r=p.control("stop",v,approved=True)
            self.assertEqual((r["stop_requested"],r["recent_controls"][0]["action"]),(True,"stop"))
            with self.assertRaises(LeaseBusy):p.control("stop",v,approved=True)
        finally:release.set()
        self.assertEqual(s.join(20)["state"],"stopped")
        s.start(self.factory,approved=True,resume=True)
        with self.assertRaises(LeaseBusy):p.control("stop",v,approved=True)
        self.assertEqual(s.join(20)["state"],"finished");self.assertEqual(self.count(self.m),3)
    def test_actual_process_exit_and_separate_recovery(self):
        e,s=self.service();r=subprocess.run([sys.executable,"-c",CHILD,str(self.p)],cwd=ROOT,
            env={**os.environ,"PYTHONPATH":str(ROOT/"programa")},capture_output=True,timeout=20)
        self.assertEqual(r.returncode,71,r.stderr.decode());p=self.panel();v=p.snapshot(e)
        self.assertEqual((v["state"],v["owned"],v["polls"],v["portfolio_observation"]["inflight"]),("running",True,1,True))
        with self.assertRaises(PermissionError):p.control("recover",v["revision"],approved=True)
        rr=p.control("recover",v["revision"],approved=True,confirmed_stopped=True)
        self.assertEqual((rr["state"],rr["recent_controls"][0]["action"]),("interrupted","recover"))
        s.start(self.factory,approved=True,resume=True);self.assertEqual(s.join(10)["reason"],"recovery_required")
        rid=e.report("r")["portfolio"]["budget"]["inflight"]["id"]
        self.port.recover_budget("p",rid,confirmed_stopped=True)
        self.workers(self.m);s.start(self.factory,approved=True,resume=True)
        final=s.join(20);self.assertEqual((final["state"],final["polls"],self.count(self.m)),("finished",3,2))
        self.assertEqual(e.report("r")["portfolio"]["budget"]["reserved_steps"],3)
    def test_panel_cli_status_no_control(self):
        self.service(signal=False)
        r=subprocess.run([sys.executable,"-m","impeto.service_panel","--db",str(self.p/"service.db"),"--id","s","status"],
            env={**os.environ,"PYTHONPATH":str(ROOT/"programa")},cwd=ROOT,capture_output=True,timeout=10)
        self.assertEqual(r.returncode,0,r.stderr.decode());self.assertEqual(json.loads(r.stdout)["state"],"configured")
    def test_real_fingerprints_same_content_and_changed(self):
        self.m["allowed_capabilities"]=["files.sha256"]
        self.m["criteria"]=[{"predicate_id":"files.sha256.verified","arguments":{"path":"a.txt"}}]
        x,e,_=self.workers(self.m);self.assertEqual(self.i.run(self.m,x.translate,e.execute,lookup=e.lookup)["status"],"completed")
        (self.root/"copy.txt").write_bytes((self.root/"a.txt").read_bytes())
        new=copy.deepcopy(self.m);new["mission_id"]="copy";new["criteria"][0]["arguments"]["path"]="copy.txt"
        y,f,_=self.workers(new)
        with self.assertRaises(PermissionError):y.compare_content(self.m,"task-001",new,"task-001",self.i)
        self.i.run(new,y.translate,f.execute,lookup=f.lookup)
        r=y.compare_content(self.m,"task-001",new,"task-001",self.i)
        self.assertEqual((r["status"],r["same_name"],r["physical_identity_proven"],r["authority"]),("same_content",False,False,False))
        (self.root/"a.txt").write_text("changed")
        fresh=copy.deepcopy(self.m);fresh["mission_id"]="changed";z,g,_=self.workers(fresh)
        self.i.run(fresh,z.translate,g.execute,lookup=g.lookup)
        r=z.compare_content(self.m,"task-001",fresh,"task-001",self.i)
        self.assertEqual((r["status"],r["same_name"]),("different_content",True))
        self.assertEqual((self.count(self.m),self.count(new),self.count(fresh)),(1,1,1))
    def test_content_journal_tamper_refused(self):
        self.m["allowed_capabilities"]=["files.sha256"];self.m["criteria"]=[{"predicate_id":"files.sha256.verified","arguments":{"path":"a.txt"}}]
        x,e,_=self.workers(self.m);self.i.run(self.m,x.translate,e.execute,lookup=e.lookup)
        with self.i.db:self.i.db.execute("UPDATE journal SET evidence=? WHERE task='task-001'",(json.dumps({"path":"a.txt","bytes":0,"sha256":"0"*64}),))
        with self.assertRaises(PermissionError):self.i.content_evidence(self.m,"task-001")
