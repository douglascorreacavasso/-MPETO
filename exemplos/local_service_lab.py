"""D12: demonstração opt-in local, somente leitura de fixtures temporárias."""
import argparse,json,sys,tempfile,time
from pathlib import Path
from contextlib import ExitStack
BASE=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(BASE/"programa"))
from impeto.core import Impeto
from impeto.portfolio import Portfolio
from impeto.events import EventSupervisor
from impeto.local_service import LocalEventService
from impeto.ipc import LocalWorker
from impeto.protocolo import canonical

def main():
    p=argparse.ArgumentParser();p.add_argument("--allow-lab",action="store_true");a=p.parse_args()
    if not a.allow_lab:raise SystemExit("Use --allow-lab para autorizar somente a bancada temporária")
    peers=BASE.parent
    with tempfile.TemporaryDirectory(prefix="impeto-d12-") as td,ExitStack() as stack:
        t=Path(td);root=t/"root";root.mkdir();(root/"example.txt").write_text("exemplo\n")
        m=json.loads((BASE/"exemplos/mission.json").read_text())
        m["criteria"]=[{"predicate_id":"files.list.contains_any","arguments":{"min_count":1}}]
        m["allowed_capabilities"]=["files.list"]
        ec=t/"executor.json";xc=t/"exegese.json"
        ec.write_text(canonical({"mission":m,"db":str(t/"e.db"),"root":str(root)}))
        ex=LocalWorker("executor",peers/"EXECUTOR-UNIVERSAL/programa",ec,m)
        xc.write_text(canonical({"mission":m,"db":str(t/"x.db"),"catalog":ex.catalog()}))
        xe=LocalWorker("exegese",peers/"EXEGESE/programa",xc,m)
        def services(mission):return xe.translate,ex.execute,ex.lookup
        i=Impeto(t/"i.db");stack.callback(i.close)
        port=Portfolio(t/"p.db",i);stack.callback(port.close)
        port.register("lab",[m],approved=True,policy={"max_steps":1,"weights":[1]})
        broker=EventSupervisor(port)
        broker.arm("clock","lab",{"mode":"clock","not_before":int(time.time()),"max_events":1,
            "tick_limit":1,"quantum":1,"chunk_ticks":1},approved=True)
        s=LocalEventService(t/"service.db","lab")
        s.configure(broker,"clock",interval_ms=50,max_polls=5,approved=True)
        def factory():
            inner=Impeto(t/"i.db");p2=Portfolio(t/"p.db",inner)
            return EventSupervisor(p2),services,lambda:(p2.close(),inner.close())
        s.start(factory,approved=True)
        result=s.join(30)
        if result["state"]=="running":
            s.stop(approved=True);result=s.join()
        report=broker.report("clock")
        print(json.dumps({"service":result["state"],"polls":result["polls"],"portfolio":report["portfolio"]["status"],
            "reserved_steps":report["portfolio"]["budget"]["reserved_steps"]},ensure_ascii=False))
        return 0 if report["portfolio"]["status"]=="completed" else 1

if __name__=="__main__":raise SystemExit(main())
