"""D13: painel local CLI/JSON para observar e controlar ciclo de vida D12.
Sem rede, execução arbitrária, ou recuperação automática da carteira.
"""
import argparse,json,sqlite3,time
from contextlib import closing
from pathlib import Path
from .events import identifier
from .core import LeaseBusy
from .protocolo import digest

class ServicePanel:
    def __init__(self,db_path,service_id):
        if not identifier(service_id):raise ValueError("ID inválido")
        self.path=Path(db_path).resolve(strict=True);self.id=service_id
        if not self.path.is_file():raise ValueError("journal inválido")
    def _db(self,write=False):
        return sqlite3.connect(self.path.as_uri()+("?mode=rw" if write else "?mode=ro"),uri=True,timeout=5)
    def _row(self,db):
        r=db.execute("SELECT config,state,owner,polls,stop,reason FROM local_services WHERE id=?",(self.id,)).fetchone()
        if r is None:raise KeyError("serviço inexistente")
        return r
    def _revision(self,r):
        # Polls podem mudar sem tornar stale uma ordem de parada à mesma geração.
        return digest([self.id,r[0],r[1],r[2],r[4]])
    def snapshot(self,broker=None):
        with closing(self._db()) as db,db:
            db.execute("BEGIN")
            row=self._row(db)
            cfg,state,owner,polls,stop,reason=row;c=json.loads(cfg)
            audit=[]
            if db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='service_panel_audit'").fetchone():
                audit=[dict(zip(("seq","action","at","revision","state"),r)) for r in db.execute(
                    "SELECT seq,action,at,revision,state FROM service_panel_audit WHERE service=? ORDER BY seq DESC LIMIT 20",(self.id,))]
        out={"id":self.id,"revision":self._revision(row),"state":state,"owned":owner is not None,
             "polls":polls,"max_polls":c["max_polls"],"remaining_polls":max(0,c["max_polls"]-polls),
             "stop_requested":bool(stop),"reason":reason,"rule":c["rule"],"portfolio":c["portfolio"],"recent_controls":audit}
        if broker is not None:
            r=broker.report(c["rule"])
            if (str(Path(broker.db.execute("PRAGMA database_list").fetchone()[2]).resolve())!=c["portfolio_db"]
                or str(Path(broker.port.impeto.db.execute("PRAGMA database_list").fetchone()[2]).resolve())!=c["impeto_db"]
                or r["portfolio_id"]!=c["portfolio"] or digest(r["policy"])!=c["rule_sha256"]):
                raise PermissionError("broker divergente")
            p=r["portfolio"];b=p["budget"]
            out["portfolio_observation"]={"status":p["status"],"reserved_steps":b["reserved_steps"],
                 "remaining_steps":b["remaining_steps"],"inflight":bool(b["inflight"]),"enabled":r["enabled"],
                 "events":[{"id":e["id"],"state":e["state"]} for e in r["events"]]}
        return out
    def control(self,action,revision,*,approved=False,confirmed_stopped=False):
        """CAS por revisão de geração, sem matar processo; recuperação exige confirmação externa."""
        if approved is not True:raise PermissionError("controle exige aprovação")
        if action not in ("stop","recover"):raise ValueError("controle inválido")
        if action=="recover" and confirmed_stopped is not True:raise PermissionError("confirme processo anterior parado")
        with closing(self._db(True)) as db,db:
            db.execute("BEGIN IMMEDIATE")
            r=self._row(db)
            if revision!=self._revision(r):raise LeaseBusy("painel desatualizado")
            if r[1]!="running" or r[2] is None:raise LeaseBusy("sem geração ativa")
            if action=="stop":
                if r[4]:raise LeaseBusy("parada já solicitada")
                db.execute("UPDATE local_services SET stop=1 WHERE id=? AND owner=?",(self.id,r[2]))
            else:
                db.execute("UPDATE local_services SET state='interrupted',owner=NULL,reason='panel_confirmed_stopped' WHERE id=? AND owner=?",(self.id,r[2]))
            db.execute("""CREATE TABLE IF NOT EXISTS service_panel_audit(
                      seq INTEGER PRIMARY KEY,service TEXT NOT NULL,action TEXT NOT NULL,
                      at REAL NOT NULL,revision TEXT NOT NULL,state TEXT NOT NULL)""")
            state=self._row(db)[1]
            db.execute("INSERT INTO service_panel_audit(service,action,at,revision,state) VALUES(?,?,?,?,?)",
                       (self.id,action,time.time(),revision,state))
        return self.snapshot()

def main():
    p=argparse.ArgumentParser(description="Painel local ÍMPETO D13")
    p.add_argument("--db",required=True);p.add_argument("--id",required=True)
    p.add_argument("action",choices=["status","stop","recover"]);p.add_argument("--revision")
    p.add_argument("--approve",action="store_true");p.add_argument("--confirmed-stopped",action="store_true")
    a=p.parse_args()
    try:
        panel=ServicePanel(a.db,a.id)
        data=panel.snapshot() if a.action=="status" else panel.control(
            a.action,a.revision,approved=a.approve,confirmed_stopped=a.confirmed_stopped)
    except (OSError,ValueError,KeyError,PermissionError,LeaseBusy,sqlite3.Error):
        print(json.dumps({"ok":False,"reason":"controle recusado ou journal indisponível"}));return 2
    print(json.dumps(data,ensure_ascii=False,indent=2));return 0

if __name__=="__main__":raise SystemExit(main())
