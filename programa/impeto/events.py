"""D11: broker local de eventos finitos e pré-autorizados. Sem daemon ou rede.
A política fixa a carteira e o quantum; sinais não carregam instruções.
"""
import json,re,time
from .protocolo import canonical,digest
from .budget import policy_of
from .core import LeaseBusy

ID=re.compile(r"[A-Za-z0-9][A-Za-z0-9_.:-]{0,95}\Z")
def identifier(v):return isinstance(v,str) and bool(ID.fullmatch(v))

class EventSupervisor:
    def __init__(self,port):
        self.port=port;self.db=port.db
        self.db.executescript("""
        CREATE TABLE IF NOT EXISTS event_rules(
            id TEXT PRIMARY KEY, portfolio TEXT NOT NULL, policy TEXT NOT NULL, enabled INTEGER NOT NULL);
        CREATE UNIQUE INDEX IF NOT EXISTS one_enabled_rule ON event_rules(portfolio) WHERE enabled=1;
        CREATE TABLE IF NOT EXISTS local_events(
            rule TEXT NOT NULL, id TEXT NOT NULL, activation TEXT NOT NULL,
            state TEXT NOT NULL, reason TEXT, accepted_at REAL NOT NULL, claimed_at REAL, closed_at REAL, PRIMARY KEY(rule,id));
        CREATE UNIQUE INDEX IF NOT EXISTS one_running_event ON local_events(rule) WHERE state='running';
        """)
    def _rule(self,rid):
        row=self.db.execute("SELECT portfolio,policy,enabled FROM event_rules WHERE id=?",(rid,)).fetchone()
        if row is None:raise KeyError("regra inexistente")
        return row[0],json.loads(row[1]),bool(row[2])
    def arm(self,rid,portfolio,policy,*,approved=False):
        if approved is not True:raise PermissionError("regra exige autorização explícita")
        common={"mode","max_events","tick_limit","quantum","chunk_ticks"}
        if (not identifier(rid) or type(policy) is not dict or
            set(policy) not in (common|{"source","event_type"},common|{"not_before"}) or
            policy["mode"] not in ("signal","clock")):
            raise ValueError("regra inválida")
        for k,limit in (("max_events",16),("tick_limit",8192),("quantum",8),("chunk_ticks",1024)):
            if type(policy[k]) is not int or not 1<=policy[k]<=limit:raise ValueError("limite inválido")
        if policy["mode"]=="signal":
            if set(policy)!=common|{"source","event_type"} or not identifier(policy["source"]) or not identifier(policy["event_type"]):
                raise ValueError("fonte/tipo inválido")
        elif (set(policy)!=common|{"not_before"} or policy["max_events"]!=1 or
              type(policy["not_before"]) is not int or not 0<=policy["not_before"]<=253402300799):
            raise ValueError("relógio requer evento único e instante UTC")
        body=canonical(policy)
        with self.db:
            self.db.execute("BEGIN IMMEDIATE")
            self.port._read(portfolio)
            if policy_of(self.db,portfolio) is None:raise ValueError("regra requer orçamento D8")
            row=self.db.execute("SELECT portfolio,policy,enabled FROM event_rules WHERE id=?",(rid,)).fetchone()
            if row:
                if row[:2]!=(portfolio,body) or not row[2]:raise PermissionError("regra imutável ou revogada")
            else:
                if self.db.execute("SELECT 1 FROM event_rules WHERE portfolio=? AND enabled=1",(portfolio,)).fetchone():
                    raise LeaseBusy("já há regra ativa")
                self.db.execute("INSERT INTO event_rules VALUES(?,?,?,1)",(rid,portfolio,body))
        return self.report(rid)
    def _enqueue(self,rid,portfolio,p,event_id):
        row=self.db.execute("SELECT state FROM local_events WHERE rule=? AND id=?",(rid,event_id)).fetchone()
        if row:return False
        if self.db.execute("SELECT count(*) FROM local_events WHERE rule=?",(rid,)).fetchone()[0]>=p["max_events"]:
            raise PermissionError("cota de eventos esgotada")
        aid="evt-"+digest([rid,portfolio,event_id])
        self.db.execute("INSERT INTO local_events VALUES(?,?,?,'queued',NULL,?,NULL,NULL)",(rid,event_id,aid,time.time()))
        return True
    def signal(self,rid,event_id,*,source,event_type):
        """Chamador local confiável. Rótulo de fonte não é autenticação de rede."""
        if not identifier(event_id):raise ValueError("evento inválido")
        with self.db:
            self.db.execute("BEGIN IMMEDIATE")
            portfolio,p,enabled=self._rule(rid)
            if not enabled or p["mode"]!="signal" or (source,event_type)!=(p["source"],p["event_type"]):
                raise PermissionError("evento não autorizado")
            accepted=self._enqueue(rid,portfolio,p,event_id)
        return accepted
    def _settle_idle_locked(self,rid,portfolio,enabled):
        """Fechar metadados de evento/sessão, não tarefas ou reservas.
        Chamado sob BEGIN IMMEDIATE da carteira. Reserva pendente ou owner
        presente impede fechamento; confirmação/reconciliação D8/D9 permanece.
        """
        from .portfolio import TERMINAL
        r=self.port.report(portfolio)
        if r["budget"]["inflight"] or any(m["owner_present"] for m in r["supervision"]["missions"]):
            return r
        terminal=r["status"] in TERMINAL
        exhausted=r["budget"]["exhausted"]
        events=self.db.execute("""SELECT id,activation,state FROM local_events
            WHERE rule=? AND state IN ('queued','running')""",(rid,)).fetchall()
        for event_id,aid,state in events:
            session=self.db.execute("SELECT state FROM activations WHERE portfolio=? AND id=?",
                                    (portfolio,aid)).fetchone()
            if terminal:new,reason="closed",r["status"]
            elif not enabled:new,reason="revoked","rule_revoked"
            elif exhausted:new,reason="closed","budget_exhausted"
            elif state=="running" and session and session[0]=="closed":
                new,reason="closed",r["status"]
            else:continue
            # Nunca fechar sessão de outra regra/carteira ou ativação manual.
            self.db.execute("UPDATE activations SET state='closed' WHERE portfolio=? AND id=? AND state='open'",
                            (portfolio,aid))
            self.db.execute("""UPDATE local_events SET state=?,reason=?,closed_at=?
                WHERE rule=? AND id=? AND state=?""",(new,reason,time.time(),rid,event_id,state))
        return r

    def settle_idle(self,rid):
        """Reconciliação sem novos polls, reservas, tradução ou execução."""
        with self.db:
            self.db.execute("BEGIN IMMEDIATE")
            portfolio,_,enabled=self._rule(rid)
            self._settle_idle_locked(rid,portfolio,enabled)
        return self.report(rid)

    def poll(self,rid,services,*,replan_for=None):
        """Cada poll no máximo um evento e chunk_ticks; autorização vem da regra local."""
        from .activation import active
        with self.db:
            self.db.execute("BEGIN IMMEDIATE")
            portfolio,p,enabled=self._rule(rid)
            settled=self._settle_idle_locked(rid,portfolio,enabled)
            if enabled and settled["budget"]["inflight"]:raise LeaseBusy("reserva pendente: reconciliar antes de retomar")
            if not enabled or settled["status"] in ("completed","cancelled","closed_incomplete") or settled["budget"]["exhausted"]:
                return self.report(rid)
            if p["mode"]=="clock" and time.time()>=p["not_before"]:
                self._enqueue(rid,portfolio,p,"clock-once")
            row=self.db.execute("""SELECT id,activation,state FROM local_events WHERE rule=?
                AND state IN ('queued','running') ORDER BY CASE state WHEN 'running' THEN 0 ELSE 1 END,rowid LIMIT 1""",(rid,)).fetchone()
            if row is None:return self.report(rid)
            event_id,aid,state=row
            existing=self.db.execute("SELECT state FROM activations WHERE portfolio=? AND id=?",(portfolio,aid)).fetchone()
            if active(self.db,portfolio) not in (None,aid):raise LeaseBusy("ativação alheia à regra")
            if state=="queued":
                self.db.execute("UPDATE local_events SET state='running',claimed_at=? WHERE rule=? AND id=?",(time.time(),rid,event_id))
        # Se o processo cair após o claim, o ID determinístico reanexa à mesma sessão.
        if not self._rule(rid)[2]:return self.settle_idle(rid)
        try:
            self.port.activate(portfolio,aid,services,approved=True,resume=existing is not None,
                  tick_limit=p["tick_limit"],quantum=p["quantum"],chunk_ticks=p["chunk_ticks"],replan_for=replan_for,_event_rule=rid)
        except (PermissionError,LeaseBusy):
            # Outra conexão pode revogar/fechar entre claim e ativação.
            # Só converte a corrida observada; outros erros permanecem visíveis.
            row=self.db.execute("SELECT state FROM local_events WHERE rule=? AND id=?",(rid,event_id)).fetchone()
            if self._rule(rid)[2] and (row is None or row[0]=="running"):raise
        return self.settle_idle(rid)
    def revoke(self,rid,*,approved=False):
        """Revoga futuras admissões; para interromper missão em curso, use cancel D9."""
        if approved is not True:raise PermissionError("revogação exige autorização")
        with self.db:
            self.db.execute("BEGIN IMMEDIATE")
            portfolio,_,_=self._rule(rid)
            self.db.execute("UPDATE event_rules SET enabled=0 WHERE id=?",(rid,))
            self.db.execute("UPDATE local_events SET state='revoked',reason='rule_revoked',closed_at=? WHERE rule=? AND state='queued'",(time.time(),rid))
            self._settle_idle_locked(rid,portfolio,False)
        return self.report(rid)
    def report(self,rid):
        portfolio,p,enabled=self._rule(rid)
        rows=[dict(zip(("id","activation_id","state","reason","accepted_at","claimed_at","closed_at"),r)) for r in self.db.execute(
            "SELECT id,activation,state,reason,accepted_at,claimed_at,closed_at FROM local_events WHERE rule=? ORDER BY rowid",(rid,))]
        for r in rows:
            r["queue_seconds"]=round(r["claimed_at"]-r["accepted_at"],3) if r["claimed_at"] is not None and r["claimed_at"]>=r["accepted_at"] else None
            r["elapsed_seconds"]=round(r["closed_at"]-r["accepted_at"],3) if r["closed_at"] is not None and r["closed_at"]>=r["accepted_at"] else None
        return {"id":rid,"portfolio_id":portfolio,"enabled":enabled,"policy":p,"events":rows,
                "portfolio":self.port.report(portfolio)}
