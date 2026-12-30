"""D7: alternância durável de missões previamente autorizadas, sem unir escopos."""
import json
import sqlite3
import re
from .core import plan,service_deferred,SERVICE_DEFERRED
from .protocolo import canonical,digest,validate

TERMINAL={"completed","closed_incomplete","cancelled"}
def key_for(m):
    return digest([m["scope"],m["mission_id"]])

class Portfolio:
    """Um banco local separado; single writer por tick. O motor mantém leases individuais."""
    def __init__(self,db_path,impeto):
        self.impeto=impeto
        # Bloqueio transitório do SQLite não equivale a uma reserva durável.
        # Espera limitada antes de adquirir o lock; BEGIN IMMEDIATE e gates
        # de proprietário/reserva continuam decidindo a admissão.
        self.db=sqlite3.connect(db_path,timeout=2)
        if self.db.execute("PRAGMA database_list").fetchone()[2] and self.db.execute("PRAGMA database_list").fetchone()[2]==self.impeto.db.execute("PRAGMA database_list").fetchone()[2]:
            self.db.close();raise ValueError("banco de carteira deve ser separado")
        self.db.execute("""CREATE TABLE IF NOT EXISTS portfolios (
          id TEXT PRIMARY KEY, body TEXT NOT NULL, cursor INTEGER NOT NULL DEFAULT 0,
          started INTEGER NOT NULL DEFAULT 0, ticks INTEGER NOT NULL DEFAULT 0)""")
        self.db.execute("""CREATE TABLE IF NOT EXISTS deferred (
          portfolio TEXT NOT NULL, mission TEXT NOT NULL, reason TEXT NOT NULL,PRIMARY KEY(portfolio,mission))""")
        from .budget import install
        install(self.db)
        from .supervisor import install as install_supervisor
        install_supervisor(self.db)
        from .activation import install as install_activation
        from .duration import install as install_duration
        install_activation(self.db)
        install_duration(self.db)
        self.db.commit()

    def close(self):self.db.close()

    def register(self,portfolio_id,missions,*,approved=False,policy=None):
        if approved is not True:raise PermissionError("ativação exige lista autorizada pelo operador")
        if not isinstance(portfolio_id,str) or not re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9_.:-]{0,95}",portfolio_id):
            raise ValueError("identificador inválido")
        if type(missions) is not list or not 1<=len(missions)<=16:raise ValueError("limite de missões inválido")
        for m in missions:
            validate("mission",m)
            plan(m)
        keys=[key_for(m) for m in missions]
        if len(set(keys))!=len(keys):raise ValueError("missão duplicada")
        body=canonical(missions)
        from .budget import policy_body
        configured=policy_body(policy,len(missions))
        with self.db:
            self.db.execute("BEGIN IMMEDIATE")
            old=self.db.execute("SELECT body FROM portfolios WHERE id=?",(portfolio_id,)).fetchone()
            if old is not None and old[0]!=body:raise PermissionError("lista imutável")
            previous=self.db.execute("SELECT body FROM budget_policy WHERE portfolio=?",(portfolio_id,)).fetchone()
            if old is not None and configured is not None and (previous is None or previous[0]!=configured):
                raise PermissionError("política global imutável")
            # Registro de missões não despacha; se uma falhar, não ativar carteira.
            for m in missions:self.impeto.register(m)
            self.db.execute("INSERT OR IGNORE INTO portfolios(id,body) VALUES(?,?)",(portfolio_id,body))
            if old is None and configured is not None:
                self.db.execute("INSERT INTO budget_policy VALUES(?,?)",(portfolio_id,configured))
        return portfolio_id

    def _read(self,portfolio_id):
        r=self.db.execute("SELECT body,cursor,started,ticks FROM portfolios WHERE id=?",(portfolio_id,)).fetchone()
        if r is None:raise KeyError("carteira não registrada")
        return json.loads(r[0]),r[1],r[2],r[3]

    def report(self,portfolio_id):
        missions,cursor,started,ticks=self._read(portfolio_id)
        reports=[{"key":key_for(m),"mission_id":m["mission_id"],"scope":m["scope"],"report":self.impeto.report(key_for(m))} for m in missions]
        deferred=dict(self.db.execute("SELECT mission,reason FROM deferred WHERE portfolio=?",(portfolio_id,)))
        for r in reports:r["deferred"]=deferred.get(r["key"]) if r["report"]["status"] not in TERMINAL else None
        states=[r["report"]["status"] for r in reports]
        status=("completed" if all(s=="completed" for s in states) else
                "closed_incomplete" if all(s in TERMINAL for s in states) else "paused")
        result={"status":status,"ticks":ticks,"cursor":cursor,"missions":reports}
        from .budget import budget_report
        budget=budget_report(self.db,portfolio_id,missions)
        if budget is not None:
            result["budget"]=budget
            from .budget import policy_of
            from .supervisor import snapshot
            sup=snapshot(self,portfolio_id,missions,reports,policy_of(self.db,portfolio_id))
            result["supervision"]=sup
            from .activation import active,details
            aid=active(self.db,portfolio_id)
            if aid is not None:result["active_activation"]=details(self.db,portfolio_id,aid)
            if budget["inflight"] or sup["cancellation_pending"]:result["status"]="paused"
            elif sup["cancel_requested"] and status!="completed":result["status"]="cancelled"
        return result

    def activate(self,portfolio_id,activation_id,services,**options):
        from .activation import run
        return run(self,portfolio_id,activation_id,services,**options)

    def close_activation(self,portfolio_id,activation_id,*,approved=False):
        from .activation import close
        return close(self,portfolio_id,activation_id,approved=approved)

    def cancel(self,portfolio_id,*,approved=False):
        from .supervisor import request_cancel
        return request_cancel(self,portfolio_id,approved=approved)

    def reconcile_cancel(self,portfolio_id,*,confirmed_stopped=False):
        from .supervisor import reconcile
        return reconcile(self,portfolio_id,confirmed_stopped=confirmed_stopped)

    def recover_budget(self,portfolio_id,reservation_id,*,confirmed_stopped=False):
        from .budget import recover
        return recover(self,portfolio_id,reservation_id,confirmed_stopped)

    def run(self,portfolio_id,services,*,approved=False,resume=False,quantum=1,max_ticks=256,replan_for=None):
        """services(missão)->(interpret, execute, lookup), configuração local por missão.
        Retomada dentro da mesma ativação faz parte da aprovação; nova ativação exige resume.
        replan_for(missão) opcional retorna um callback de ordenação da cauda.
        O cursor só avança após retorno do motor, que mantém seu próprio journal.
        """
        if approved is not True:raise PermissionError("execução exige aprovação explícita")
        if type(quantum) is not int or not 1<=quantum<=8 or type(max_ticks) is not int or not 1<=max_ticks<=1024:
            raise ValueError("orçamento de escalonamento inválido")
        from .budget import policy_of,run as run_budget
        if policy_of(self.db,portfolio_id) is not None:
            return run_budget(self,portfolio_id,services,resume=resume,quantum=quantum,max_ticks=max_ticks,replan_for=replan_for)
        with self.db:
            self.db.execute("BEGIN IMMEDIATE")
            missions,_,started,_=self._read(portfolio_id)
            if started and not resume:raise PermissionError("retomada de carteira exige autorização")
            if not started and not resume and any(self.impeto.db.execute("SELECT started FROM missions WHERE id=?",(key_for(m),)).fetchone()[0] is not None for m in missions):
                raise PermissionError("carteira inclui missão já iniciada; autorize retomada")
            self.db.execute("UPDATE portfolios SET started=1 WHERE id=?",(portfolio_id,))
        # Limite é por ativação; limites de cada missão continuam independentes.
        deferred_now=set()
        for _ in range(max_ticks):
            with self.db:
                self.db.execute("BEGIN IMMEDIATE")
                missions,cursor,_,_=self._read(portfolio_id)
                pending=[(cursor+i)%len(missions) for i in range(len(missions))
                         if key_for(missions[(cursor+i)%len(missions)]) not in deferred_now
                         and self.impeto.report(key_for(missions[(cursor+i)%len(missions)]))["status"] not in TERMINAL]
                if not pending:break
                idx=pending[0];m=missions[idx]
                try:
                    translate,execute,lookup=services(json.loads(canonical(m)))
                    replanner=replan_for(json.loads(canonical(m))) if replan_for is not None else None
                    if replanner is not None and not callable(replanner):raise ValueError("replanner inválido")
                except (ConnectionError,TimeoutError,sqlite3.OperationalError):
                    k=key_for(m);deferred_now.add(k)
                    self.db.execute("INSERT OR REPLACE INTO deferred VALUES(?,?,?)",(portfolio_id,k,"serviço temporariamente indisponível"))
                    self.db.execute("UPDATE portfolios SET cursor=?,ticks=ticks+1 WHERE id=?",((idx+1)%len(missions),portfolio_id))
                    continue
                result=self.impeto.run(m,translate,execute,lookup=lookup,resume=True,max_steps=quantum,replanner=replanner)
                k=key_for(m)
                if service_deferred(result):
                    deferred_now.add(k)
                    self.db.execute("INSERT OR REPLACE INTO deferred VALUES(?,?,?)",(portfolio_id,k,SERVICE_DEFERRED))
                else:
                    self.db.execute("DELETE FROM deferred WHERE portfolio=? AND mission=?",(portfolio_id,k))
                self.db.execute("UPDATE portfolios SET cursor=?,ticks=ticks+1 WHERE id=?",((idx+1)%len(missions),portfolio_id))
        return self.report(portfolio_id)
