"""D25: entrega local de um pedido BIM/Gerente a uma regra pré-autorizada.
Não interpreta texto como autorização, não abre filas, não cria missões ou inicia serviços.
"""
import json
import re
import sqlite3
import time
from pathlib import Path
from .events import identifier
from .protocolo import canonical,digest,validate
from .budget import policy_of

SOURCE="bim-gerente"
EVENT_TYPE="pedido-confirmado"
_REQUIRED={"titulo","nome","linguagem","arquivo","o_que_fazer","pronto_quando","teste","interface",
           "texto_do_doug","origem","programa","prioridade"}
_OPTIONAL={"modelo","sem_modelo","pasta_alvo"}
_LISTS={"pronto_quando","teste","interface"}

def _pedido(pedido):
    """Forma de montar_pedido (BIM), somente dados; campos desconhecidos são recusados."""
    if type(pedido) is not dict or not _REQUIRED <= pedido.keys() <= _REQUIRED|_OPTIONAL:
        raise ValueError("forma do pedido Gerente inválida")
    for k,v in pedido.items():
        if k in _LISTS:
            if type(v) is not list or len(v)>6 or any(type(x) is not str or not x.strip() or len(x)>4096 for x in v):
                raise ValueError("lista de pedido inválida")
        elif k=="prioridade":
            if type(v) is not int or not 1<=v<=99:raise ValueError("prioridade inválida")
        elif k=="sem_modelo":
            if type(v) is not bool:raise ValueError("marcador inválido")
        elif type(v) is not str or len(v)>8192 or not v.strip():
            raise ValueError("texto de pedido inválido")
    if not pedido["teste"] or pedido["linguagem"] not in ("python","js") or not re.fullmatch(r"[a-z][a-z0-9_]{0,39}",pedido["nome"]):
        raise ValueError("pedido sem teste, linguagem ou nome válida")
    raw=canonical(pedido)
    if len(raw.encode("utf-8"))>32768:raise ValueError("pedido excede limite")
    return json.loads(raw)

class GerenteHandoff:
    """Adaptador de um host local confiável, sem API remota ou novo estado persistido."""
    def __init__(self,broker,rule):
        if not identifier(rule):raise ValueError("regra inválida")
        self.broker=broker;self.rule=rule

    def _binding(self,pedido,mission):
        d=_pedido(pedido);validate("mission",mission)
        m=json.loads(canonical(mission))
        r=self.broker.report(self.rule);p=r["policy"]
        if (p["mode"]!="signal" or (p["source"],p["event_type"])!=(SOURCE,EVENT_TYPE)
            or p["max_events"]!=1):
            raise PermissionError("regra não reservada para pedido único do Gerente")
        port=self.broker.port;missions,_,_,_=port._read(r["portfolio_id"])
        if missions!=[m] or m["allowed_effects"]!=["read_only"]:
            raise PermissionError("missão única, explícita e somente leitura exigida")
        # A autoridade continua no host/registro; a revisão só correlaciona os dados.
        # Identidade local dos bancos impede reutilizar revisão em outro journal.
        paths=[obj.execute("PRAGMA database_list").fetchone()[2] for obj in (port.db,port.impeto.db)]
        if not all(paths):raise PermissionError("journals duráveis exigidos")
        stamp=digest({"purpose":"bim-gerente-d25","pedido":d,"mission":m,"rule":self.rule,
                      "portfolio":r["portfolio_id"],"policy":p,"budget":policy_of(port.db,r["portfolio_id"]),
                      "journals":[str(Path(path).resolve()) for path in paths]})
        return d,m,r,stamp

    def review(self,pedido,mission):
        """Retorna exatamente o que o operador deve revisar; nenhuma fila alterada."""
        d,m,r,stamp=self._binding(pedido,mission)
        if not r["enabled"]:raise PermissionError("regra revogada")
        return {"pedido":d,"mission":m,"rule":self.rule,"portfolio":r["portfolio_id"],
                "policy":r["policy"],"budget_policy":policy_of(self.broker.db,r["portfolio_id"]),
                "revision":stamp,"event_id":"pedido-"+stamp}

    def submit(self,pedido,mission,revision,*,approved=False):
        if approved is not True:raise PermissionError("confirmação explícita do operador exigida")
        proof=self.review(pedido,mission)
        if revision!=proof["revision"]:raise PermissionError("revisão divergente; revise novamente")
        accepted=self.broker.signal(self.rule,proof["event_id"],source=SOURCE,event_type=EVENT_TYPE)
        return {"accepted":accepted,"event_id":proof["event_id"],"revision":proof["revision"]}

    def observe(self,pedido,mission,revision):
        """Situação do evento exato e da missão; nunca afirma prova por texto."""
        _,_,r,stamp=self._binding(pedido,mission)
        if revision!=stamp:raise PermissionError("revisão divergente")
        event=next((e for e in r["events"] if e["id"]=="pedido-"+stamp),None)
        if event is None:return {"event_id":"pedido-"+stamp,"status":"not_admitted"}
        return {"event":event,"event_id":event["id"],"status":r["portfolio"]["status"],
                "enabled":r["enabled"],"budget":r["portfolio"]["budget"],
                "mission":r["portfolio"]["missions"][0]}


class GerenteHost:
    """D26: sessão local explicitamente provisionada; sem mapeamento por texto.

    A fábrica e o serviço D12 já configurado pertencem ao operador confiável.
    A sessão liga UMA ficha completa e UMA missão pré-aprovada; não instala workers.
    """
    def __init__(self,service,factory,pedido,mission,*,approved=False):
        from .local_service import LocalEventService
        if approved is not True:raise PermissionError("provisionamento explícito exigido")
        if not isinstance(service,LocalEventService) or not callable(factory):
            raise ValueError("serviço/fábrica local D12 exigidos")
        self._service=service;self._factory=factory
        self._pedido=_pedido(pedido);validate("mission",mission)
        self._mission=json.loads(canonical(mission))
        self._proof=self._review()

    def _context(self):
        from contextlib import contextmanager
        from .service_panel import ServicePanel
        @contextmanager
        def open_context():
            broker,_,close=self._factory()
            try:
                report=self._service.report()
                cfg=report["config"]
                panel=ServicePanel(self._service.path,self._service.id).snapshot(broker)
                if panel["rule"]!=cfg["rule"] or panel["portfolio"]!=cfg["portfolio"]:
                    raise PermissionError("configuração de serviço divergente")
                yield GerenteHandoff(broker,cfg["rule"]),report
            finally:close()
        return open_context()

    def _review(self):
        with self._context() as (h,s):
            p=h.review(self._pedido,self._mission)
            revision=digest({"handoff":p["revision"],"service":s["id"],
                             "service_db":self._service.path,"config":s["config"]})
            return {**p,"handoff_revision":p["revision"],"revision":revision,
                    "service":s["id"],"service_config":s["config"]}

    def review(self):
        p=self._review()
        if p!=self._proof:raise PermissionError("vínculo do host mudou")
        return json.loads(canonical(p))

    def _status_once(self):
        with self._context() as (h,s):
            if s["config"]!=self._proof["service_config"]:
                raise PermissionError("configuração mudou")
            event=h.observe(self._pedido,self._mission,self._proof["handoff_revision"])
            # Estados de serviço e missão são observações locais, não transação distribuída.
            return {"event":event,"service":s}

    def status(self):
        """Consulta somente leitura; uma reserva concorrente pode bloquear SQLite.
        Repetir somente a observação, nunca a confirmação/sinalização.
        """
        until=time.monotonic()+2
        while True:
            try:return self._status_once()
            except sqlite3.OperationalError as exc:
                code=getattr(exc,"sqlite_errorcode",0)
                busy=(code & 0xff) in (sqlite3.SQLITE_BUSY,sqlite3.SQLITE_LOCKED)
                if not busy or time.monotonic()>=until:raise
                time.sleep(0.02)

    def confirm(self,revision,*,approved=False):
        if approved is not True:raise PermissionError("confirmação explícita exigida")
        p=self.review()
        if revision!=p["revision"]:raise PermissionError("revisão divergente")
        with self._context() as (h,s):
            if s["config"]!=p["service_config"]:raise PermissionError("configuração mudou")
            before=h.observe(self._pedido,self._mission,p["handoff_revision"])
            if before["status"]=="not_admitted" and s["state"]!="configured":
                raise PermissionError("serviço sem início autorizado disponível")
            admission=h.submit(self._pedido,self._mission,p["handoff_revision"],approved=True)
            observation=h.observe(self._pedido,self._mission,p["handoff_revision"])
        start_error=False
        # Reenvio explícito pode iniciar só um evento ainda enfileirado em serviço
        # nunca iniciado. Parada, falha ou interrupção exigem recuperação D12/D8.
        if observation["event"]["state"]=="queued" and s["state"]=="configured":
            try:self._service.start(self._factory,approved=True)
            except Exception:
                # O sinal pode estar duravelmente admitido mesmo que o início falhe.
                # Nunca afirmar que começou, nunca apagar ou reenfileirar o evento.
                start_error=True
        return {"admission":admission,"start_error":start_error,**self.status()}
