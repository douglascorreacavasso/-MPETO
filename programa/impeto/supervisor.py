"""D9: supervisão cooperativa de carteira com orçamento D8. Sem daemon, sem kill."""
import time
from .portfolio import key_for, TERMINAL

def install(db):
    db.execute("""CREATE TABLE IF NOT EXISTS supervision (
        portfolio TEXT PRIMARY KEY, started_at REAL NOT NULL, cancel_requested INTEGER NOT NULL DEFAULT 0)""")

def begin(db, portfolio):
    db.execute("INSERT OR IGNORE INTO supervision(portfolio,started_at) VALUES(?,?)",(portfolio,time.time()))

def cancelled(db, portfolio):
    row=db.execute("SELECT cancel_requested FROM supervision WHERE portfolio=?",(portfolio,)).fetchone()
    return bool(row and row[0])

def request_cancel(port, portfolio, *, approved=False):
    """Primeiro registra intenção; propagação é repetível, inclusive após interrupção."""
    if approved is not True:raise PermissionError("cancelamento exige autorização")
    from .budget import policy_of
    with port.db:
        port.db.execute("BEGIN IMMEDIATE")
        port._read(portfolio)
        if policy_of(port.db,portfolio) is None:
            raise ValueError("supervisor requer carteira com orçamento D8")
        begin(port.db,portfolio)
        port.db.execute("UPDATE supervision SET cancel_requested=1 WHERE portfolio=?",(portfolio,))
    return reconcile(port,portfolio)

def reconcile(port,portfolio,*,confirmed_stopped=False):
    if not cancelled(port.db,portfolio):return port.report(portfolio)
    missions,_,_,_=port._read(portfolio)
    # Uma transação para todos os controles da base ÍMPETO. Não adquire lease,
    # não reenvia comando; proprietário ativo (inclusive expirado) deve liberar.
    port.impeto.cancel_idle_many([key_for(m) for m in missions],confirmed_stopped=confirmed_stopped)
    return port.report(portfolio)

def estimate(port,mission,report):
    """Contagem de tarefas restantes, não previsão de duração medida.
    Descoberta ainda aberta tem limite superior pelo orçamento autorizado.
    """
    outstanding=sum(t["state"] not in {"succeeded","failed","blocked","cancelled","uncertain","skipped"} for t in report["tasks"])
    if report["status"] in TERMINAL:return 0
    if report.get("discovery"):
        return max(outstanding,mission["budget"]["max_tasks"]-len(report["tasks"])+outstanding)
    return outstanding

def snapshot(port,portfolio,missions,reports,policy):
    row=port.db.execute("SELECT started_at,cancel_requested FROM supervision WHERE portfolio=?",(portfolio,)).fetchone()
    elapsed=max(0,time.time()-row[0]) if row else 0
    pending=[]
    for i,(m,r) in enumerate(zip(missions,reports)):
        remaining=estimate(port,m,r["report"])
        control=port.impeto.db.execute("SELECT owner FROM controls WHERE mission=?",(key_for(m),)).fetchone()
        p={"key":key_for(m),"remaining_tasks_estimate":remaining,"owner_present":bool(control and control[0])}
        if "deadline_seconds" in policy:
            p["deadline_seconds"]=policy["deadline_seconds"][i]
            seconds=remaining*policy["seconds_per_task"]
            if policy.get("learned_seconds"):
                from .duration import estimate_seconds
                seconds,learned=estimate_seconds(port,m,r["report"],policy["seconds_per_task"])
                p["learned_tasks"]=learned;p["estimated_seconds"]=seconds
            p["slack_seconds"]=round(policy["deadline_seconds"][i]-elapsed-seconds,3)
        pending.append(p)
    requested=bool(row and row[1])
    return {"cancel_requested":requested,"missions":pending,
            "cancellation_pending":requested and any(p["owner_present"] or r["report"]["status"] not in TERMINAL for p,r in zip(pending,reports))}
