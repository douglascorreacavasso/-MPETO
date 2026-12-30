"""D12: loop local opt-in, finito e cooperativo sobre regras D11.
O host fornece a fábrica confiável; nenhuma instalação, rede externa ou auto-start.
D27: CAIN local opcional, apenas propostas de cauda.
"""
import json, sqlite3, threading, time, uuid
from pathlib import Path
from contextlib import closing
from .events import identifier
from .protocolo import canonical,digest
from .core import LeaseBusy

class LocalEventService:
    def __init__(self,db_path,service_id):
        if not identifier(service_id):raise ValueError("ID inválido")
        self.path=str(Path(db_path).resolve());self.id=service_id
        self._thread=None;self._wake=threading.Event();self._lock=threading.Lock()
        with closing(self._db()) as db,db:
            db.execute("""CREATE TABLE IF NOT EXISTS local_services(
                id TEXT PRIMARY KEY, config TEXT NOT NULL, state TEXT NOT NULL,
                owner TEXT, polls INTEGER NOT NULL DEFAULT 0, stop INTEGER NOT NULL DEFAULT 0,
                reason TEXT)""")
    def _db(self):return sqlite3.connect(self.path,timeout=5)
    def _row(self,db):
        row=db.execute("SELECT config,state,owner,polls,stop,reason FROM local_services WHERE id=?",(self.id,)).fetchone()
        if row is None:raise KeyError("serviço não configurado")
        return row
    def configure(self,broker,rule,*,interval_ms=1000,max_polls=60,approved=False,cain=None):
        if approved is not True:raise PermissionError("configuração exige autorização")
        if type(interval_ms) is not int or not 10<=interval_ms<=60000 or type(max_polls) is not int or not 1<=max_polls<=10000:
            raise ValueError("intervalo/cota inválidos")
        report=broker.report(rule)
        if not report["enabled"]:raise PermissionError("regra revogada")
        port_path=broker.db.execute("PRAGMA database_list").fetchone()[2]
        impeto_path=broker.port.impeto.db.execute("PRAGMA database_list").fetchone()[2]
        if not port_path or not impeto_path or self.path in (port_path,impeto_path):raise ValueError("bancos duráveis separados exigidos")
        config={"rule":rule,"portfolio":report["portfolio_id"],"rule_sha256":digest(report["policy"]),
                "portfolio_db":str(Path(port_path).resolve()),"impeto_db":str(Path(impeto_path).resolve()),
                "interval_ms":interval_ms,"max_polls":max_polls}
        if cain is not None:
            from .cain import CainProvider
            CainProvider.from_config(cain)  # valida, não abre conexão
            config["cain"]=json.loads(canonical(cain))
        raw=canonical(config)
        with closing(self._db()) as db,db:
            db.execute("BEGIN IMMEDIATE")
            previous=db.execute("SELECT config FROM local_services WHERE id=?",(self.id,)).fetchone()
            if previous and previous[0]!=raw:raise PermissionError("configuração imutável")
            db.execute("INSERT OR IGNORE INTO local_services(id,config,state) VALUES(?,?,'configured')",(self.id,raw))
        return self.report()
    def report(self):
        with closing(self._db()) as db:
            cfg,state,owner,polls,stop,reason=self._row(db)
        return {"id":self.id,"config":json.loads(cfg),"state":state,"owned":owner is not None,
                "polls":polls,"stop_requested":bool(stop),"reason":reason}
    def start(self,factory,*,approved=False,resume=False):
        """factory() no próprio thread fornece (broker, services, close)."""
        if approved is not True:raise PermissionError("início exige autorização")
        if not callable(factory):raise ValueError("fábrica inválida")
        with self._lock:
            if self._thread and self._thread.is_alive():raise LeaseBusy("serviço local ativo")
            owner=uuid.uuid4().hex
            with closing(self._db()) as db,db:
                db.execute("BEGIN IMMEDIATE")
                cfg,state,old,polls,_,_=self._row(db);cfg=json.loads(cfg)
                if old is not None:raise LeaseBusy("executor do serviço ainda registrado")
                if ((state=="configured" and resume is not False) or
                    (state in ("stopped","faulted","interrupted") and resume is not True) or
                    state not in ("configured","stopped","faulted","interrupted") or polls>=cfg["max_polls"]):
                    raise PermissionError("serviço fechado, sem saldo ou retomada não autorizada")
                db.execute("UPDATE local_services SET state='running',owner=?,stop=0,reason=NULL WHERE id=?",(owner,self.id))
            self._wake.clear()
            self._thread=threading.Thread(target=self._run,args=(owner,cfg,factory),name="impeto-local-"+self.id,daemon=False)
            try:self._thread.start()
            except BaseException:
                self._finish(owner,"faulted","thread_start_failed");raise
        return self.report()
    def _finish(self,owner,state,reason):
        with closing(self._db()) as db,db:
            db.execute("UPDATE local_services SET state=?,owner=NULL,reason=? WHERE id=? AND owner=?",(state,reason,self.id,owner))
    def _run(self,owner,cfg,factory):
        close=None;state="faulted";reason="service_error"
        try:
            broker,services,close=factory()
            r=broker.report(cfg["rule"])
            if (str(Path(broker.db.execute("PRAGMA database_list").fetchone()[2]).resolve())!=cfg["portfolio_db"] or
                str(Path(broker.port.impeto.db.execute("PRAGMA database_list").fetchone()[2]).resolve())!=cfg["impeto_db"] or
                r["portfolio_id"]!=cfg["portfolio"] or digest(r["policy"])!=cfg["rule_sha256"]):
                raise PermissionError("fábrica fora da configuração")
            # Configuração persistida, incluída na revisão D26. O provedor
            # não participa de admissões; só recebe a cauda elegível.
            replan_for=None
            if "cain" in cfg:
                from .cain import CainProvider
                replan_for=CainProvider.from_config(cfg["cain"]).replan_for
            while True:
                # Observar mudanças externas entre polls: não usar snapshot antigo
                # para decidir se um novo poll pode ser reservado.
                r=broker.report(cfg["rule"])
                with closing(self._db()) as db,db:
                    db.execute("BEGIN IMMEDIATE")
                    _,_,current,polls,stop,_=self._row(db)
                    if current!=owner:return
                    if stop:state,reason="stopped","operator_stop";break
                    if r["portfolio"]["budget"]["inflight"]:raise LeaseBusy("reserva pendente; reconciliar D8")
                    if not r["enabled"]:
                        broker.settle_idle(cfg["rule"])
                        state,reason="finished","rule_revoked";break
                    if r["portfolio"]["status"] in ("completed","cancelled","closed_incomplete") or r["portfolio"]["budget"]["exhausted"]:
                        broker.settle_idle(cfg["rule"])
                        state,reason="finished","portfolio_terminal";break
                    if len(r["events"])>=r["policy"]["max_events"] and all(e["state"] in ("closed","revoked") for e in r["events"]):
                        state,reason="finished","event_quota_closed";break
                    if polls>=cfg["max_polls"]:state,reason="finished","poll_limit";break
                    # Reserva do poll antes de chamar broker; nunca reembolsada.
                    db.execute("UPDATE local_services SET polls=polls+1 WHERE id=? AND owner=?",(self.id,owner))
                r=broker.poll(cfg["rule"],services,replan_for=replan_for)
                self._wake.wait(cfg["interval_ms"]/1000)
                self._wake.clear()
        except LeaseBusy:state,reason="faulted","recovery_required"
        except Exception:state,reason="faulted","service_error"
        finally:
            try:
                if close is not None:close()
            except Exception:state,reason="faulted","close_failed"
            self._finish(owner,state,reason)
    def stop(self,*,approved=False):
        if approved is not True:raise PermissionError("parada exige autorização")
        with closing(self._db()) as db,db:
            db.execute("BEGIN IMMEDIATE")
            self._row(db)
            db.execute("UPDATE local_services SET stop=1 WHERE id=? AND state='running'",(self.id,))
        self._wake.set()
        return self.report()
    def join(self,timeout=None):
        if self._thread is not None:self._thread.join(timeout)
        return self.report()
    def recover(self,*,approved=False,confirmed_stopped=False):
        """Apenas proprietário comprovadamente parado; não recupera reserva D8."""
        if approved is not True or confirmed_stopped is not True:raise PermissionError("confirmação externa exigida")
        with self._lock:
            if self._thread and self._thread.is_alive():raise LeaseBusy("thread ainda ativo")
            with closing(self._db()) as db,db:
                db.execute("BEGIN IMMEDIATE")
                _,state,owner,_,_,_=self._row(db)
                if state!="running" or owner is None:raise ValueError("sem proprietário interrompido")
                db.execute("UPDATE local_services SET state='interrupted',owner=NULL,reason='operator_confirmed_stopped' WHERE id=?",(self.id,))
        return self.report()
