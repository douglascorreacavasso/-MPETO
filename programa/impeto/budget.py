"""D8: política de admissão durável. Reserva passos antes do trabalho; nunca reembolsa."""
import json
import sqlite3
import time
from fractions import Fraction
from .protocolo import canonical
from .core import LeaseBusy,service_deferred,SERVICE_DEFERRED
from .portfolio import key_for,TERMINAL

def policy_body(policy,count):
    if policy is None:return None
    if (type(policy) is not dict or set(policy) not in ({"max_steps","weights"},{"max_steps","weights","deadline_seconds","seconds_per_task"},{"max_steps","weights","deadline_seconds","seconds_per_task","learned_seconds"})
        or type(policy["max_steps"]) is not int or not 1<=policy["max_steps"]<=8192
        or type(policy["weights"]) is not list or len(policy["weights"])!=count
        or any(type(w) is not int or not 1<=w<=8 for w in policy["weights"])):
        raise ValueError("política global inválida")
    if "deadline_seconds" in policy:
        ds=policy["deadline_seconds"]
        if (type(ds) is not list or len(ds)!=count or any(type(v) is not int or not 1<=v<=604800 for v in ds)
            or type(policy["seconds_per_task"]) is not int or not 1<=policy["seconds_per_task"]<=60):
            raise ValueError("prazos ou estimativa inválidos")
    if "learned_seconds" in policy and type(policy["learned_seconds"]) is not bool:raise ValueError("aprendizado inválido")
    return canonical(policy)

def install(db):
    db.executescript("""
      CREATE TABLE IF NOT EXISTS budget_policy (portfolio TEXT PRIMARY KEY, body TEXT NOT NULL);
      CREATE TABLE IF NOT EXISTS reservations (id INTEGER PRIMARY KEY, portfolio TEXT NOT NULL,
        mission TEXT NOT NULL, steps INTEGER NOT NULL CHECK(steps>0), state TEXT NOT NULL);
      CREATE UNIQUE INDEX IF NOT EXISTS one_inflight_budget ON reservations(portfolio) WHERE state='reserved';
    """)

def policy_of(db,portfolio):
    row=db.execute("SELECT body FROM budget_policy WHERE portfolio=?",(portfolio,)).fetchone()
    return json.loads(row[0]) if row else None

def budget_report(db,portfolio,missions):
    policy=policy_of(db,portfolio)
    if policy is None:return None
    used=dict(db.execute("SELECT mission,sum(steps) FROM reservations WHERE portfolio=? GROUP BY mission",(portfolio,)))
    inflight=db.execute("SELECT id,mission,steps FROM reservations WHERE portfolio=? AND state='reserved'",(portfolio,)).fetchone()
    total=sum(used.values());remaining=policy["max_steps"]-total
    return {"max_steps":policy["max_steps"],"reserved_steps":total,"remaining_steps":remaining,
            "exhausted":remaining<=0,"allocations":[{"key":key_for(m),"weight":w,"reserved_steps":used.get(key_for(m),0)}
                  for m,w in zip(missions,policy["weights"])],
            "inflight":dict(zip(("id","key","steps"),inflight)) if inflight else None}

def recover(port,portfolio,reservation_id,confirmed_stopped):
    """Apenas depois de confirmação humana de que o processo anterior parou. Sem reembolso."""
    if confirmed_stopped is not True:raise PermissionError("confirme o encerramento do processo anterior")
    if type(reservation_id) is not int:raise ValueError("reserva inválida")
    with port.db:
        port.db.execute("BEGIN IMMEDIATE")
        row=port.db.execute("SELECT mission FROM reservations WHERE portfolio=? AND id=? AND state='reserved'",(portfolio,reservation_id)).fetchone()
        if row is None:raise ValueError("reserva não está pendente")
        control=port.impeto.db.execute("SELECT owner,expires FROM controls WHERE mission=?",(row[0],)).fetchone()
        if control and control[0] and control[1]>time.time():raise LeaseBusy("lease da missão ainda ativa")
        port.db.execute("UPDATE reservations SET state='abandoned' WHERE id=?",(reservation_id,))

def _event_admitted(db,portfolio,aid):
    """Gate de cada reserva, na mesma transação do orçamento.
    Revogar não desfaz a reserva já admitida e não cancela a missão.
    """
    if aid is None or not aid.startswith("evt-"):return True
    return db.execute("""SELECT 1 FROM local_events e JOIN event_rules r ON r.id=e.rule
        WHERE r.portfolio=? AND e.activation=? AND e.state='running' AND r.enabled=1""",
        (portfolio,aid)).fetchone() is not None

def run(port,portfolio,services,*,resume,quantum,max_ticks,replan_for,activation_id=None):
    from .supervisor import begin,cancelled,reconcile,estimate
    from .activation import guard,remaining as activation_remaining,consume
    from .duration import capture,estimate_seconds
    db=port.db
    if cancelled(db,portfolio):return reconcile(port,portfolio)
    with db:
        db.execute("BEGIN IMMEDIATE")
        missions,_,started,_=port._read(portfolio)
        if not _event_admitted(db,portfolio,activation_id):return port.report(portfolio)
        guard(db,portfolio,activation_id)
        if budget_report(db,portfolio,missions)["inflight"]:raise LeaseBusy("reserva pendente: reconciliar antes de retomar")
        if started and not resume:raise PermissionError("retomada de carteira exige autorização")
        if not started and not resume and any(port.impeto.db.execute("SELECT started FROM missions WHERE id=?",(key_for(m),)).fetchone()[0] is not None for m in missions):
            raise PermissionError("carteira inclui missão já iniciada; autorize retomada")
        db.execute("UPDATE portfolios SET started=1 WHERE id=?",(portfolio,))
        begin(db,portfolio)
    deferred_now=set()
    for _ in range(max_ticks):
        # Reserva e cursor são confirmados antes de chamar quaisquer serviços.
        with db:
            db.execute("BEGIN IMMEDIATE")
            missions,cursor,_,_=port._read(portfolio)
            if cancelled(db,portfolio) or not _event_admitted(db,portfolio,activation_id):break
            guard(db,portfolio,activation_id)
            if not activation_remaining(db,portfolio,activation_id):break
            b=budget_report(db,portfolio,missions)
            if b["inflight"]:raise LeaseBusy("outra reserva pendente")
            if b["exhausted"]:break
            pending=[idx for idx,m in enumerate(missions) if key_for(m) not in deferred_now
                     and port.impeto.report(key_for(m))["status"] not in TERMINAL]
            if not pending:break
            # Serviço virtual ponderado; desempate round-robin. Frações exatas.
            policy=policy_of(db,portfolio)
            if policy.get("learned_seconds"):
                for mission in missions:capture(db,port.impeto,mission)
            def rank(i):
                weighted=(Fraction(b["allocations"][i]["reserved_steps"]+1,b["allocations"][i]["weight"]),(i-cursor)%len(missions))
                if "deadline_seconds" not in policy:return weighted
                remaining=estimate(port,missions[i],port.impeto.report(key_for(missions[i])))
                # Tempo decorrido é comum a todas as missões; menor folga primeiro.
                seconds=(estimate_seconds(port,missions[i],port.impeto.report(key_for(missions[i])),policy["seconds_per_task"])[0]
                         if policy.get("learned_seconds") else remaining*policy["seconds_per_task"])
                return (policy["deadline_seconds"][i]-seconds,*weighted)
            idx=min(pending,key=rank)
            m=missions[idx];k=key_for(m);steps=min(quantum,b["remaining_steps"])
            consume(db,portfolio,activation_id)
            rid=db.execute("INSERT INTO reservations(portfolio,mission,steps,state) VALUES(?,?,?,'reserved')",(portfolio,k,steps)).lastrowid
            db.execute("UPDATE portfolios SET cursor=?,ticks=ticks+1 WHERE id=?",((idx+1)%len(missions),portfolio))
        # Uma falha inesperada deixa a reserva pendente, sem possibilidade de reembolso.
        try:
            translate,execute,lookup=services(json.loads(canonical(m)))
            replanner=replan_for(json.loads(canonical(m))) if replan_for is not None else None
            if replanner is not None and not callable(replanner):raise ValueError("replanner inválido")
        except (ConnectionError,TimeoutError,sqlite3.OperationalError):
            with db:
                db.execute("BEGIN IMMEDIATE")
                deferred_now.add(k)
                db.execute("INSERT OR REPLACE INTO deferred VALUES(?,?,?)",(portfolio,k,"serviço temporariamente indisponível"))
                if db.execute("UPDATE reservations SET state='deferred' WHERE id=? AND state='reserved'",(rid,)).rowcount!=1:
                    raise LeaseBusy("reserva substituída")
            continue
        if cancelled(db,portfolio):
            reconcile(port,portfolio)
            with db:
                db.execute("BEGIN IMMEDIATE")
                if db.execute("UPDATE reservations SET state='cancelled' WHERE id=? AND state='reserved'",(rid,)).rowcount!=1:
                    raise LeaseBusy("reserva substituída")
            break
        result=port.impeto.run(m,translate,execute,lookup=lookup,resume=True,max_steps=steps,replanner=replanner)
        waiting=service_deferred(result)
        with db:
            db.execute("BEGIN IMMEDIATE")
            if db.execute("UPDATE reservations SET state=? WHERE id=? AND state='reserved'",
                          ("deferred" if waiting else "settled",rid)).rowcount!=1:
                raise LeaseBusy("reserva substituída")
            if waiting:
                deferred_now.add(k)
                db.execute("INSERT OR REPLACE INTO deferred VALUES(?,?,?)",(portfolio,k,SERVICE_DEFERRED))
            else:
                db.execute("DELETE FROM deferred WHERE portfolio=? AND mission=?",(portfolio,k))
            if policy_of(db,portfolio).get("learned_seconds"):capture(db,port.impeto,m)
    return reconcile(port,portfolio) if cancelled(db,portfolio) else port.report(portfolio)
