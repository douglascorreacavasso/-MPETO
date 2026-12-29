"""D21: seleção explícita de plataforma, sem fallback POSIX não autorizado."""
import json,os,tempfile,unittest
from pathlib import Path
from impeto.core import Impeto
from impeto.ipc import LocalWorker
from impeto.protocolo import canonical
from exegese.core import Interpreter

@unittest.skipIf(os.name=="nt","recusa do candidato Windows no host não Windows")
class D21(unittest.TestCase):
    def test_unavailable_native_worker_keeps_mission_recoverable(self):
        with tempfile.TemporaryDirectory() as t:
            p=Path(t);root=p/"root";root.mkdir();(root/"a.txt").write_bytes(b"alpha")
            base=Path(__file__).resolve().parents[1]
            m=json.loads((base/"exemplos/mission.json").read_text());m["allowed_capabilities"]=["files.stat","files.sha256"]
            m["criteria"]=[{"predicate_id":"files.stat.size_is","arguments":{"path":"a.txt","bytes":5}},
                            {"predicate_id":"files.sha256.verified","arguments":{"path":"a.txt"}}]
            cfg=p/"e.json";cfg.write_text(canonical({"mission":m,"root":str(root),"db":str(p/"e.db"),
                    "windows_candidate":{"approved":True,"root_identity":[10,20]}}))
            e=LocalWorker("executor",base.parent/"EXECUTOR-UNIVERSAL/programa",cfg,m)
            with self.assertRaisesRegex(ConnectionError,"unavailable"):e.catalog()
            # Tradução já conhecida; disponibilidade é verificada separadamente.
            x=Interpreter(p/"x.db");i=Impeto(p/"i.db")
            try:
                r=i.run(m,x.translate,e.execute,lookup=e.lookup,dependencies={"task-002":["task-001"]})
                self.assertEqual(r["status"],"paused")
                self.assertEqual([t["state"] for t in r["tasks"]],["dispatching","pending"])
                self.assertEqual([t["attempts"] for t in r["tasks"]],[1,0])
                r=i.run(m,x.translate,e.execute,lookup=e.lookup,resume=True)
                self.assertEqual([t["attempts"] for t in r["tasks"]],[1,0])
                self.assertFalse((p/"e.db").exists())
                self.assertEqual((root/"a.txt").read_bytes(),b"alpha")
            finally:x.close();i.close()
