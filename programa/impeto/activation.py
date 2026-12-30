"""D10: estação de ativação persistente, limitada por ticks, acionada localmente.
Não é daemon; a chamada explícita pode retomar após recuperação D8.
"""
import re
from .core import LeaseBusy

def install(db):
    db.executescript("""
    CREATE TABLE IF NOT EXISTS activations(
      portfolio TEXT NOT NULL, id TEXT NOT NULL, tick_limit INTEGER NOT NULL,
      quantum INTEGER NOT NULL, consumed INTEGER NOT NULL DEFAULT 0,
      state TEXT NOT NULL, PRIMARY KEY(portfolio,id));
    CREATE UNIQUE INDEX IF NOT EXISTS one_open_activation ON activations(portfolio) WHERE state='open';
    """)

def active(db,portfolio):
    row=db.execute("SELECT id FROM activations WHERE portfolio=? AND state='open'",(portfolio,)).fetchone()
    return row[0] if row else None

def details(db,portfolio,aid):
    r=db.execute("SELECT id,tick_limit,quantum,consumed,state FROM activations WHERE portfolio=? AND id=?",(portfolio,aid)).fetchone()
    if r is None:raise KeyError("ativação não registrada")
    return dict(zip(("id","tick_limit","quantum","consumed_ticks","state"),r))

def guard(db,portfolio,aid):
    if active(db,portfolio)!=aid:raise LeaseBusy("ativação pendente ou divergente")

def remaining(db,portfolio,aid):
    if aid is None:return True
    s=details(db,portfolio,aid)
    return s["state"]=="open" and s["consumed_ticks"]<s["tick_limit"]

def consume(db,portfolio,aid):
    if aid is not None and db.execute("""UPDATE activations SET consumed=consumed+1
        WHERE portfolio=? AND id=? AND state='open' AND consumed<tick_limit""",(portfolio,aid)).rowcount!=1:
        raise LeaseBusy("ativação sem saldo ou substituída")

def run(port,portfolio,aid,services,*,approved=False,resume=False,tick_limit=256,quantum=1,chunk_ticks=256,replan_for=None,_event_rule=None):
    from .budget import policy_of,budget_report,run as run_budget
    if approved is not True:raise PermissionError("ativação exige autorização")
    if (not isinstance(aid,str) or not re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9_.:-]{0,95}",aid)
        or type(tick_limit) is not int or not 1<=tick_limit<=8192
        or type(quantum) is not int or not 1<=quantum<=8
        or type(chunk_ticks) is not int or not 1<=chunk_ticks<=1024):
        raise ValueError("ativação inválida")
    db=port.db
    with db:
        db.execute("BEGIN IMMEDIATE")
        missions,_,_,_=port._read(portfolio)
        if aid.startswith("evt-"):
            if _event_rule is None:raise PermissionError("prefixo reservado ao broker de eventos")
            row=db.execute("""SELECT r.enabled FROM local_events e JOIN event_rules r ON r.id=e.rule
                WHERE e.rule=? AND r.portfolio=? AND e.activation=? AND e.state='running'""",(_event_rule,portfolio,aid)).fetchone()
            if not row or not row[0]:raise PermissionError("evento não autorizado ou revogado")
        elif _event_rule is not None:raise PermissionError("ID de ativação não é de evento")
        if policy_of(db,portfolio) is None:raise ValueError("ativação exige orçamento D8")
        r=db.execute("SELECT tick_limit,quantum,state FROM activations WHERE portfolio=? AND id=?",(portfolio,aid)).fetchone()
        if r is None:
            if resume:raise KeyError("ativação não existe")
            if active(db,portfolio) or budget_report(db,portfolio,missions)["inflight"]:raise LeaseBusy("ativação ou reserva pendente")
            db.execute("INSERT INTO activations VALUES(?,?,?,?,0,'open')",(portfolio,aid,tick_limit,quantum))
        else:
            if (tick_limit,quantum)!=r[:2]:raise PermissionError("configuração imutável")
            if resume is not True:raise PermissionError("retomada exige autorização")
    state=details(db,portfolio,aid)
    if state["state"]=="open":
        result=run_budget(port,portfolio,services,resume=True,quantum=quantum,max_ticks=chunk_ticks,replan_for=replan_for,activation_id=aid)
        with db:
            db.execute("BEGIN IMMEDIATE")
            if not budget_report(db,portfolio,missions)["inflight"] and (
                not remaining(db,portfolio,aid) or result["status"] in {"completed","closed_incomplete","cancelled"} or result["budget"]["exhausted"]):
                db.execute("UPDATE activations SET state='closed' WHERE portfolio=? AND id=? AND state='open'",(portfolio,aid))
    result=port.report(portfolio)
    result["activation"]=details(db,portfolio,aid)
    return result

def close(port,portfolio,aid,*,approved=False):
    """Encerra apenas a sessão de ticks; não cancela missão nem reembolsa."""
    from .budget import budget_report
    if approved is not True:raise PermissionError("encerramento exige autorização")
    with port.db:
        port.db.execute("BEGIN IMMEDIATE")
        missions,_,_,_=port._read(portfolio)
        guard(port.db,portfolio,aid)
        if budget_report(port.db,portfolio,missions)["inflight"]:raise LeaseBusy("reserva pendente")
        port.db.execute("UPDATE activations SET state='closed' WHERE portfolio=? AND id=?",(portfolio,aid))
    return details(port.db,portfolio,aid)
