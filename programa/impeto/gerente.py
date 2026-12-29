"""D25: entrega local de um pedido BIM/Gerente a uma regra pré-autorizada.
Não interpreta texto como autorização, não abre filas, não cria missões ou inicia serviços.
"""
import json
import re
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
