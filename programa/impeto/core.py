"""Motor de metas finitas D3: DAG, descoberta delimitada, journal e retomada local."""
import json
import re
import sqlite3
import time
import uuid
from .protocolo import canonical, digest, validate
from .discovery import search_spec, discovery_seed, expand, settle_observed
from .proof import receipt_correlated, verified_observation, unverified_outcome_valid
from .goal_logic import goal_conflict

NAME = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,79}\Z")
TERMINAL = {"succeeded", "failed", "blocked", "cancelled", "uncertain", "skipped"}
LEASE_SECONDS = 60
TRANSLATION_DEFERRED = "interpretador temporariamente indisponível"
LOOKUP_DEFERRED = "consulta de recibo temporariamente indisponível"
SERVICE_DEFERRED = "serviço temporariamente indisponível"


def service_deferred(report):
    """Motivo persistido de pausa, não conclusão nem autorização de retry."""
    return (report["status"] == "paused" and any(
        (t["state"],t["reason"]) in {("pending",TRANSLATION_DEFERRED),
                                    ("dispatching",LOOKUP_DEFERRED)}
        for t in report["tasks"]))

class LeaseBusy(RuntimeError):
    pass

class LeaseLost(RuntimeError):
    pass

def plan(mission, *, dependencies=None, priorities=None):
    """Critérios autorizados -> DAG de tarefas. Sidecar local não amplia a missão."""
    validate("mission", mission)
    tasks = []
    spec = search_spec(mission)
    if spec is not None and (dependencies or priorities):
        raise ValueError("DAG dinâmico derivado internamente; sidecar não aceito")
    criteria = [discovery_seed()] if spec is not None else mission["criteria"]
    for index, criterion in enumerate(criteria):
        pred, args = criterion["predicate_id"], criterion["arguments"]
        if pred == "files.list.contains_any" and set(args) == {"min_count"} and type(args["min_count"]) is int and 1 <= args["min_count"] <= 50:
            instruction, cap = "listar arquivos", "files.list"
        elif pred == "files.sha256.verified" and set(args) == {"path"} and isinstance(args["path"], str) and NAME.fullmatch(args["path"]):
            instruction, cap = "calcular sha256 de " + args["path"], "files.sha256"
        elif (pred=="files.sha256.equals" and set(args)=={"path","sha256"} and isinstance(args["path"],str)
              and NAME.fullmatch(args["path"]) and isinstance(args["sha256"],str) and re.fullmatch("[a-f0-9]{64}",args["sha256"])):
            instruction,cap="calcular sha256 de "+args["path"],"files.sha256"
        elif (pred=="files.stat.size_at_most" and set(args)=={"path","max_bytes"} and isinstance(args["path"],str)
              and NAME.fullmatch(args["path"]) and type(args["max_bytes"]) is int and 0<=args["max_bytes"]<=1048576):
            instruction,cap="verificar tamanho de "+args["path"],"files.stat"
        elif (pred == "files.stat.size_is" and set(args) == {"path", "bytes"} and
              isinstance(args["path"], str) and NAME.fullmatch(args["path"]) and
              type(args["bytes"]) is int and 0 <= args["bytes"] <= 1048576):
            instruction, cap = "verificar tamanho de " + args["path"], "files.stat"
        elif (pred == "files.text_count.at_least" and set(args)=={"path","needle","min_count"}
              and isinstance(args["path"],str) and NAME.fullmatch(args["path"])
              and isinstance(args["needle"],str) and 1<=len(args["needle"])<=80
              and args["needle"].isprintable() and '"' not in args["needle"] and bool(args["needle"].strip())
              and type(args["min_count"]) is int and 1<=args["min_count"]<=1048576):
            instruction, cap = 'contar ocorrências de "'+args["needle"]+'" em '+args["path"],"files.text_count"
        elif (pred=="files.line_count.at_least" and set(args)=={"path","min_lines"}
              and isinstance(args["path"],str) and NAME.fullmatch(args["path"])
              and type(args["min_lines"]) is int and 1<=args["min_lines"]<=1048576):
            instruction,cap="contar linhas de "+args["path"],"files.line_count"
        elif (pred=="files.word_count.at_least" and set(args)=={"path","min_words"}
              and isinstance(args["path"],str) and NAME.fullmatch(args["path"])
              and type(args["min_words"]) is int and 1<=args["min_words"]<=1048576):
            instruction,cap="contar palavras de "+args["path"],"files.word_count"
        elif (pred=="files.text_stats.at_least" and set(args)=={"path","min_words","min_lines"}
              and isinstance(args["path"],str) and NAME.fullmatch(args["path"])
              and all(type(args[k]) is int and 1<=args[k]<=1048576 for k in ("min_words","min_lines"))):
            instruction,cap="medir texto de "+args["path"],"files.text_stats"
        else:
            raise ValueError("critério sem método: " + pred)
        if cap not in mission["allowed_capabilities"] or "read_only" not in mission["allowed_effects"]:
            raise PermissionError("critério fora das capacidades autorizadas")
        tasks.append({"id": f"task-{index+1:03d}", "instruction": instruction, "capability": cap, "criterion": criterion})
    if spec is None:
        conflict = goal_conflict(criteria)
        if conflict is not None:
            raise ValueError(f"critérios incompatíveis: {conflict[0]} e {conflict[1]}")
    if len(tasks) > mission["budget"]["max_tasks"]:
        raise ValueError("lista ultrapassa orçamento")
    dependencies = {} if dependencies is None else dependencies
    priorities = {} if priorities is None else priorities
    ids = {t["id"] for t in tasks}
    if not isinstance(dependencies, dict) or not isinstance(priorities, dict) or set(dependencies) - ids or set(priorities) - ids:
        raise ValueError("sidecar contém tarefa desconhecida")
    for t in tasks:
        tid = t["id"]
        deps = dependencies.get(tid, [])
        rank = priorities.get(tid, 0)
        if (not isinstance(deps, list) or len(deps) > 32 or not all(isinstance(d, str) for d in deps)
            or set(deps) - ids or len(set(deps)) != len(deps) or tid in deps):
            raise ValueError("dependências inválidas")
        if type(rank) is not int or not -100 <= rank <= 100:
            raise ValueError("prioridade fora de -100..100")
        t.update(depends_on=sorted(deps), priority=rank)
    # Kahn: detectar ciclo antes de registrar/despachar qualquer ação.
    waiting = {t["id"]: set(t["depends_on"]) for t in tasks}
    ready = {k for k, v in waiting.items() if not v}
    while ready:
        for k in ready:
            del waiting[k]
        for v in waiting.values():
            v.difference_update(ready)
        ready = {k for k, v in waiting.items() if not v}
    if waiting:
        raise ValueError("DAG cíclico")
    return tasks

def expected_inputs(task):
    if task["capability"] == "files.list":
        return {"path": ".", "max_entries": 50}
    if task["capability"]=="files.text_count":
        a=task["criterion"]["arguments"]
        return {"path":a["path"],"needle":a["needle"]}
    return {"path": task["criterion"]["arguments"]["path"]}

def command_matches(mission, task, cmd):
    validate("command", cmd)
    cap = task["capability"]
    inputs = expected_inputs(task)
    verifier = cap + ".receipt"
    return (
        cmd["mission_id"] == mission["mission_id"] and cmd["task_id"] == task["id"]
        and cmd["scope"] == mission["scope"] and cmd["capability"] == cap
        and cmd["capability_version"] == "1.0.0" and cmd["effect_class"] == "read_only"
        and cmd["depends_on"] == task["depends_on"] and cmd["inputs"] == inputs
        and cmd["verifier"] == verifier and cmd["timeout_seconds"] <= min(30, mission["budget"]["max_duration_seconds"])
        and cmd["preconditions"] == [{"predicate_id": "scope.root.authorized", "arguments": {}}]
        and cmd["postconditions"] == [{"predicate_id": verifier, "arguments": inputs}])

def verified(cmd, receipt, evidence, task):
    """Prova da operação E satisfação do critério; nunca confundir as duas."""
    if (cmd["capability"] != task["capability"] or cmd["task_id"] != task["id"]
        or cmd["inputs"] != expected_inputs(task) or not verified_observation(cmd, receipt, evidence)):
        return False
    pred = task["criterion"]["predicate_id"]
    a = task["criterion"]["arguments"]
    cap = task["capability"]
    if cap == "files.list":
        return pred == "files.list.contains_any" and len(evidence["entries"]) >= a["min_count"]
    if cap == "files.stat":
        return (evidence["bytes"] <= a["max_bytes"] if pred == "files.stat.size_at_most"
                else pred == "files.stat.size_is" and evidence["bytes"] == a["bytes"])
    if cap == "files.text_count":
        return pred in ("files.text_count.at_least", "files.text_count.observed") and evidence["matches"] >= a["min_count"]
    if cap == "files.line_count":
        return pred in ("files.line_count.at_least", "files.line_count.observed") and evidence["lines"] >= a["min_lines"]
    if cap == "files.word_count":
        return pred == "files.word_count.at_least" and evidence["words"] >= a["min_words"]
    if cap == "files.text_stats":
        return (pred == "files.text_stats.at_least" and evidence["words"] >= a["min_words"]
                and evidence["lines"] >= a["min_lines"])
    if cap == "files.sha256":
        return (pred == "files.sha256.verified" or
                (pred == "files.sha256.equals" and evidence["sha256"] == a["sha256"]))
    return False


def classify_outcome(cmd, recovered, task, *, within_deadline):
    """Decisão da missão a partir de retorno correlacionado.
    Retém prova válida mesmo quando a meta não foi satisfeita; nunca aprende
    de uma evidência inválida nem apresenta um efeito desconhecido como falha certa.
    """
    try:
        receipt, evidence = recovered
        if not receipt_correlated(cmd, receipt):
            raise ValueError("recibo divergente")
        status, effect = receipt["status"], receipt["effect_status"]
        if status == "succeeded":
            if not verified_observation(cmd, receipt, evidence):
                raise ValueError("observação divergente")
            if not within_deadline:
                return "failed", "recibo verificado após o prazo", receipt, evidence
            if verified(cmd, receipt, evidence, task):
                return "succeeded", None, receipt, evidence
            return "failed", "observação válida; critério não satisfeito", receipt, evidence
        # Um retorno explícito sem prova de efeito não comprova um critério.
        if not unverified_outcome_valid(receipt,evidence):
            raise ValueError("estado e evidência incompatíveis")
        if status == "uncertain" or effect == "unknown":
            return "uncertain", "efeito não confirmado pelo executor", receipt, None
        if effect == "none" and status in ("failed", "blocked", "cancelled"):
            return status, "executor retornou " + status, receipt, None
    except Exception:
        pass
    return "uncertain", "recibo ou evidência inválidos; resultado não confirmado", None, None


def _normalize(body):
    t = json.loads(body)
    t.setdefault("depends_on", [])
    t.setdefault("priority", 0)
    return t

class Impeto:
    def __init__(self, db_path):
        self.db = sqlite3.connect(db_path)
        self.db.executescript("""
            CREATE TABLE IF NOT EXISTS missions (id TEXT PRIMARY KEY, body TEXT NOT NULL, started REAL);
            CREATE TABLE IF NOT EXISTS tasks (mission TEXT NOT NULL, id TEXT NOT NULL, body TEXT NOT NULL, state TEXT NOT NULL, receipt TEXT, PRIMARY KEY(mission,id));
            CREATE TABLE IF NOT EXISTS journal (mission TEXT NOT NULL, task TEXT NOT NULL, command TEXT, attempts INTEGER NOT NULL DEFAULT 0, reason TEXT, evidence TEXT, PRIMARY KEY(mission,task));
            CREATE TABLE IF NOT EXISTS controls (mission TEXT PRIMARY KEY, cancelled INTEGER NOT NULL DEFAULT 0, owner TEXT, expires REAL);
            CREATE TABLE IF NOT EXISTS discovery (mission TEXT PRIMARY KEY, phase TEXT NOT NULL,
               eligible INTEGER, selected INTEGER, proposal TEXT, found_task TEXT, found_path TEXT);
            CREATE TABLE IF NOT EXISTS discovery_pool (mission TEXT PRIMARY KEY,names TEXT NOT NULL,cursor INTEGER NOT NULL);
            CREATE TABLE IF NOT EXISTS discovery_replans (mission TEXT NOT NULL,cursor INTEGER NOT NULL,source TEXT NOT NULL,ranking_hash TEXT NOT NULL,PRIMARY KEY(mission,cursor));
        """)
        self.db.commit()

    def close(self):
        self.db.close()

    def register(self, mission, *, dependencies=None, priorities=None):
        validate("mission",mission)
        spec=search_spec(mission)
        key = digest([mission["scope"], mission["mission_id"]])
        body = canonical(mission)
        with self.db:
            self.db.execute("BEGIN IMMEDIATE")
            self.db.execute("INSERT OR IGNORE INTO missions VALUES(?,?,NULL)", (key, body))
            if self.db.execute("SELECT body FROM missions WHERE id=?", (key,)).fetchone()[0] != body:
                raise ValueError("missão imutável após registro")
            old = [_normalize(r[0]) for r in self.db.execute("SELECT body FROM tasks WHERE mission=? ORDER BY id", (key,))]
            if spec is not None:
                old=[t for t in old if t["id"]=="task-001"]
                self.db.execute("INSERT OR IGNORE INTO discovery (mission,phase) VALUES(?,'discovering')",(key,))
            # Retomar plano persistido sem necessidade de reenviar o sidecar.
            elif old:
                if dependencies is None:
                    dependencies = {t["id"]:t["depends_on"] for t in old}
                if priorities is None:
                    priorities = {t["id"]:t["priority"] for t in old}
            tasks = plan(mission, dependencies=dependencies, priorities=priorities)
            if old and canonical(old) != canonical(tasks):
                raise ValueError("DAG e prioridades imutáveis após registro")
            for t in tasks:
                self.db.execute("INSERT OR IGNORE INTO tasks VALUES(?,?,?,'pending',NULL)", (key,t["id"],canonical(t)))
                self.db.execute("INSERT OR IGNORE INTO journal (mission,task) VALUES(?,?)", (key,t["id"]))
            self.db.execute("INSERT OR IGNORE INTO controls (mission) VALUES(?)", (key,))
        return key

    def register_proposal(self,mission,commands,*,approved=False):
        """Gate explícito: o DAG proposto tem de cobrir exatamente os critérios autorizados."""
        if approved is not True:raise PermissionError("proposta exige aprovação explícita")
        validate("mission",mission)
        if search_spec(mission) is not None:raise ValueError("DAG de busca dinâmica é interno")
        if type(commands) is not list or not commands or len(commands)>16:
            raise ValueError("proposta inválida")
        for c in commands:validate("command",c)
        by_id={c["task_id"]:c for c in commands}
        expected=plan(mission)
        if len(by_id)!=len(commands) or set(by_id)!={t["id"] for t in expected}:
            raise ValueError("proposta deve corresponder a todos os critérios")
        deps={tid:c["depends_on"] for tid,c in by_id.items()}
        tasks=plan(mission,dependencies=deps)
        if any(not command_matches(mission,t,by_id[t["id"]]) for t in tasks):
            raise PermissionError("comando proposto diverge dos critérios")
        # Persistir apenas DAG local; comandos de execução continuam sujeitos à tradução normal.
        return self.register(mission,dependencies=deps)

    def report(self, key):
        # Um único snapshot SQLite, inclusive quando chamado dentro da
        # transação de cancelamento. Não altera a transação do chamador.
        self.db.execute("SAVEPOINT mission_report")
        try:
            return self._report(key)
        finally:
            self.db.execute("RELEASE mission_report")

    def _report(self, key):
        rows = self.db.execute("""SELECT t.id,t.state,t.receipt,coalesce(j.attempts,0),j.reason
            FROM tasks t LEFT JOIN journal j ON t.mission=j.mission AND t.id=j.task
            WHERE t.mission=? ORDER BY t.id""", (key,)).fetchall()
        if not rows:
            raise KeyError("missão não encontrada")
        states = [r[1] for r in rows]
        status = ("completed" if all(s == "succeeded" for s in states) else
                  "cancelled" if all(s in TERMINAL for s in states) and "cancelled" in states else
                  "closed_incomplete" if all(s in TERMINAL for s in states) else "paused")
        out={"status":status, "tasks":[{"id":i,"state":s,"receipt":json.loads(r) if r else None,
                  "attempts":a,"reason":reason} for i,s,r,a,reason in rows]}
        search=self.db.execute("SELECT phase,eligible,selected,proposal,found_task,found_path FROM discovery WHERE mission=?",(key,)).fetchone()
        if search is not None:
            phase,eligible,selected,proposal,found_task,found_path=search
            if phase=="matched": status="completed"
            elif phase=="cancelled": status="cancelled"
            elif phase in ("blocked","exhausted"):
                status="closed_incomplete"
            else: status="paused"
            out["status"]=status
            out["discovery"]={"phase":phase,"eligible":eligible,"selected":selected,
                             "proposal":proposal,"found_task":found_task,"found_path":found_path}
            pool=self.db.execute("SELECT cursor FROM discovery_pool WHERE mission=?",(key,)).fetchone()
            if pool is not None:
                out["discovery"]["materialized"]=pool[0]
                out["discovery"]["replans"]=[{"cursor":c,"source":s,"ranking_sha256":h}
                    for c,s,h in self.db.execute("SELECT cursor,source,ranking_hash FROM discovery_replans WHERE mission=? ORDER BY cursor",(key,))]
        return out

    def reference_evidence(self,mission,task_id):
        """Entrega apenas observação de listagem estática já verificada no journal local."""
        validate("mission",mission)
        key=digest([mission["scope"],mission["mission_id"]])
        row=self.db.execute("""SELECT t.body,t.receipt,j.command,j.evidence,m.body FROM tasks t
            JOIN journal j ON t.mission=j.mission AND t.id=j.task JOIN missions m ON m.id=t.mission
            WHERE t.mission=? AND t.id=? AND t.state='succeeded'""",(key,task_id)).fetchone()
        if row is None or row[4]!=canonical(mission):raise PermissionError("sem evidência verificada desta missão")
        task=_normalize(row[0]);receipt,command,evidence=map(json.loads,row[1:4])
        if (task["capability"]!="files.list" or task["criterion"]["predicate_id"]!="files.list.contains_any"
            or search_spec(mission) is not None or not command_matches(mission,task,command) or not verified(command,receipt,evidence,task)):
            raise PermissionError("listagem não comprovada")
        return {"command":command,"receipt":receipt,"evidence":evidence}

    def content_evidence(self,mission,task_id):
        """D13: somente tarefa SHA-256 estática concluída e validada no journal."""
        validate("mission",mission)
        key=digest([mission["scope"],mission["mission_id"]])
        row=self.db.execute("""SELECT t.body,t.receipt,j.command,j.evidence,m.body FROM tasks t
            JOIN journal j ON t.mission=j.mission AND t.id=j.task JOIN missions m ON m.id=t.mission
            WHERE t.mission=? AND t.id=? AND t.state='succeeded'""",(key,task_id)).fetchone()
        if row is None or row[4]!=canonical(mission):raise PermissionError("sem fingerprint comprovado")
        task=_normalize(row[0]);receipt,command,evidence=map(json.loads,row[1:4])
        if (task["capability"]!="files.sha256" or task["criterion"]["predicate_id"] not in ("files.sha256.verified","files.sha256.equals")
            or search_spec(mission) is not None or not command_matches(mission,task,command) or not verified(command,receipt,evidence,task)
            or receipt["effect_status"]!="verified" or receipt["verification"]["status"]!="passed"):
            raise PermissionError("fingerprint não comprovado")
        return {"command":command,"receipt":receipt,"evidence":evidence}

    def cancel(self, key):
        """Solicita cancelamento durável; não interrompe I/O em curso."""
        with self.db:
            if self.db.execute("UPDATE controls SET cancelled=1 WHERE mission=?", (key,)).rowcount != 1:
                raise KeyError("missão não encontrada")

    def cancel_idle_many(self, keys, *, confirmed_stopped=False):
        """Sinaliza todas as missões; fecha só as sem proprietário, preservando recibos.
        Proprietário expirado não implica processo parado; recuperação segue explícita.
        """
        with self.db:
            self.db.execute("BEGIN IMMEDIATE")
            for key in keys:
                row=self.db.execute("SELECT owner,expires FROM controls WHERE mission=?",(key,)).fetchone()
                if row is None:raise KeyError("missão não encontrada")
                self.db.execute("UPDATE controls SET cancelled=1 WHERE mission=?",(key,))
                if row[0] is not None:
                    if confirmed_stopped is not True or row[1] is None or row[1]>time.time():continue
                    self.db.execute("UPDATE controls SET owner=NULL,expires=NULL WHERE mission=?",(key,))
                mission=json.loads(self.db.execute("SELECT body FROM missions WHERE id=?",(key,)).fetchone()[0])
                settle_observed(self.db,key,mission)
                if self.report(key)["status"]!="paused":continue
                self.db.execute("""UPDATE journal SET reason='cancelamento da carteira' WHERE mission=? AND task IN
                    (SELECT id FROM tasks WHERE mission=? AND state NOT IN ('succeeded','failed','blocked','cancelled','uncertain','skipped'))""",(key,key))
                self.db.execute("""UPDATE tasks SET state=CASE WHEN state='dispatching' THEN 'uncertain' ELSE 'cancelled' END
                    WHERE mission=? AND state NOT IN ('succeeded','failed','blocked','cancelled','uncertain','skipped')""",(key,))
                self.db.execute("UPDATE discovery SET phase='cancelled' WHERE mission=? AND phase NOT IN ('matched','exhausted','blocked')",(key,))

    def _claim(self, key, resume):
        token = uuid.uuid4().hex
        now = time.time()
        with self.db:
            self.db.execute("BEGIN IMMEDIATE")
            start = self.db.execute("SELECT started FROM missions WHERE id=?", (key,)).fetchone()[0]
            owner, expiry = self.db.execute("SELECT owner,expires FROM controls WHERE mission=?", (key,)).fetchone()
            if owner is not None and expiry > now:
                raise LeaseBusy("missão já possui executor de fila ativo")
            if start is not None and not resume:
                raise PermissionError("retomada exige ativação explícita")
            if start is None:
                start = now
                self.db.execute("UPDATE missions SET started=? WHERE id=?", (start,key))
            self.db.execute("UPDATE controls SET owner=?, expires=? WHERE mission=?", (token, now+LEASE_SECONDS,key))
        return token, start

    def _fence(self, key, token):
        now = time.time()
        if self.db.execute("UPDATE controls SET expires=? WHERE mission=? AND owner=? AND expires>?",
                           (now+LEASE_SECONDS,key,token,now)).rowcount != 1:
            raise LeaseLost("lease expirou ou foi substituída")

    def _finish(self, key, token, tid, state, reason=None, receipt=None, evidence=None):
        with self.db:
            self._fence(key, token)
            self.db.execute("UPDATE tasks SET state=?,receipt=? WHERE mission=? AND id=?",
                            (state,canonical(receipt) if receipt is not None else None,key,tid))
            self.db.execute("UPDATE journal SET reason=?,evidence=? WHERE mission=? AND task=?",
                            (reason,canonical(evidence) if evidence is not None else None,key,tid))

    def _defer(self, key, token, tid, reason):
        # Somente anotação: manter estado, comando, tentativa e eventual prova.
        with self.db:
            self._fence(key, token)
            self.db.execute("UPDATE journal SET reason=? WHERE mission=? AND task=?", (reason,key,tid))

    def _abandon(self, key, token, state, reason):
        with self.db:
            self._fence(key, token)
            self.db.execute("""UPDATE journal SET reason=? WHERE mission=? AND task IN
                 (SELECT id FROM tasks WHERE mission=? AND state NOT IN ('succeeded','failed','blocked','cancelled','uncertain','skipped'))""",
                 (reason,key,key))
            self.db.execute("""UPDATE tasks SET state=CASE WHEN state='dispatching' THEN 'uncertain' ELSE ? END
                WHERE mission=? AND state NOT IN ('succeeded','failed','blocked','cancelled','uncertain','skipped')""", (state,key))

            self.db.execute("UPDATE discovery SET phase=? WHERE mission=? AND phase NOT IN ('matched','exhausted','blocked','cancelled')",(state,key))

    def _reduce_dependencies(self, key, token):
        """Fechar bloqueios transitivos sem consumir quantum ou chamar workers."""
        while True:
            rows = self.db.execute("SELECT id,body,state FROM tasks WHERE mission=?", (key,)).fetchall()
            states = {tid:s for tid,_,s in rows}
            outstanding = [(_normalize(body),s) for _,body,s in rows if s not in TERMINAL]
            blocked = [(t,s) for t,s in outstanding
                       if any(states[d] in TERMINAL - {"succeeded"} for d in t["depends_on"])]
            if not blocked:
                return outstanding, states
            for t,s in blocked:
                # Um despacho anterior sem recibo jamais vira uma falha certa.
                self._finish(key,token,t["id"],"uncertain" if s=="dispatching" else "blocked",
                             "predecessor não satisfeito")

    def _settle(self, key, token, mission, end, proposer, replanner):
        """Redução da fila: concluir por prova já obtida, parar ou liberar aptas.
        O quantum limita trabalho externo, não as transições internas.
        """
        with self.db:
            self._fence(key, token)
        # expand resolve match/terminalidade previamente observados mesmo se
        # houve parada; nunca materializa nova onda após cancelamento/prazo.
        expand(self,key,token,mission,end,proposer,replanner)
        if self.report(key)["status"] != "paused":
            return [], {}
        cancelled = self.db.execute("SELECT cancelled FROM controls WHERE mission=?", (key,)).fetchone()[0]
        if cancelled or time.time() >= end:
            self._abandon(key,token,"cancelled" if cancelled else "blocked",
                          "cancelamento solicitado" if cancelled else "prazo da missão esgotado")
            return [], {}
        return self._reduce_dependencies(key,token)

    def run(self, mission, interpret, execute, *, resume=False, max_steps=None, dependencies=None, priorities=None, lookup=None, proposer=None, replanner=None):
        """Loop finito. Callbacks locais confiáveis; repetição só de leitura idempotente."""
        if max_steps is not None and (type(max_steps) is not int or max_steps < 1):
            raise ValueError("max_steps inválido")
        key = self.register(mission, dependencies=dependencies, priorities=priorities)
        current = self.report(key)
        if current["status"] != "paused":
            return current
        token, start = self._claim(key, resume)
        end = start + mission["budget"]["max_duration_seconds"]
        limit = mission["budget"]["max_attempts_per_task"]
        steps = 0
        deferred_now = set()
        try:
            while max_steps is None or steps < max_steps:
                outstanding, states = self._settle(key,token,mission,end,proposer,replanner)
                if not outstanding:
                    break
                ready = [(t,s) for t,s in outstanding if all(states[d]=="succeeded" for d in t["depends_on"])]
                if not ready:
                    raise RuntimeError("DAG registrado sem tarefa executável")
                viable = [(t,s) for t,s in ready if t["id"] not in deferred_now]
                if not viable:
                    # Apta pelo DAG, mas aguardando serviço; não é deadlock.
                    break
                task,state = min(viable,key=lambda x:(x[1]!="dispatching",-x[0]["priority"],x[0]["id"]))
                tid = task["id"]
                saved, attempts = self.db.execute("SELECT command,attempts FROM journal WHERE mission=? AND task=?", (key,tid)).fetchone()
                steps += 1
                if attempts and not saved:
                    self._finish(key,token,tid,"uncertain","despacho anterior sem comando persistido")
                    continue
                try:
                    cmd = json.loads(saved) if saved else (
                        interpret(mission,tid,task["instruction"],task["depends_on"]) if task["depends_on"]
                        else interpret(mission,tid,task["instruction"]))
                    if not command_matches(mission,task,cmd):
                        raise ValueError("comando divergente do plano")
                except (ConnectionError, TimeoutError, sqlite3.OperationalError):
                    if attempts:
                        self._finish(key,token,tid,"uncertain","comando persistido não reconciliado")
                    else:
                        self._defer(key,token,tid,TRANSLATION_DEFERRED)
                        deferred_now.add(tid)
                    continue
                except Exception:
                    self._finish(key,token,tid,"uncertain" if attempts else "failed","interpretação inválida ou comando divergente")
                    continue
                recovered = None
                if attempts and lookup is not None:
                    try:
                        recovered = lookup(cmd)
                    except (ConnectionError, TimeoutError, sqlite3.OperationalError):
                        # A ausência de resposta não equivale a lookup None.
                        self._defer(key,token,tid,LOOKUP_DEFERRED)
                        deferred_now.add(tid)
                        continue
                    except Exception:
                        self._finish(key,token,tid,"uncertain","reconciliação recusada")
                        continue
                if recovered is None:
                    if attempts >= limit:
                        self._finish(key,token,tid,"uncertain","tentativas esgotadas sem recibo")
                        continue
                    with self.db:
                        self._fence(key,token)
                        if self.db.execute("SELECT cancelled FROM controls WHERE mission=?", (key,)).fetchone()[0]:
                            continue
                        if time.time() >= end:
                            continue
                        self.db.execute("UPDATE journal SET command=?,attempts=attempts+1,reason=NULL WHERE mission=? AND task=?", (canonical(cmd),key,tid))
                        self.db.execute("UPDATE tasks SET state='dispatching' WHERE mission=? AND id=?", (key,tid))
                    try:
                        recovered = execute(cmd)
                    except (ConnectionError, TimeoutError, sqlite3.OperationalError):
                        # Ausência de confirmação: manter journal para lookup/replay idempotente.
                        with self.db:
                            self._fence(key,token)
                            self.db.execute("UPDATE journal SET reason='recibo não recebido' WHERE mission=? AND task=?", (key,tid))
                        continue
                    except PermissionError:
                        self._finish(key,token,tid,"uncertain" if attempts else "failed",
                                     "replay recusado; efeito anterior não confirmado" if attempts else "executor recusou comando")
                        continue
                    except Exception:
                        self._finish(key,token,tid,"uncertain","retorno do executor indeterminado")
                        continue
                outcome, reason, receipt, evidence = classify_outcome(
                    cmd, recovered, task, within_deadline=time.time() < end)
                self._finish(key,token,tid,outcome,reason,receipt,evidence)
            # Mesmo na fronteira exata do quantum, fechar decisões internas.
            self._settle(key,token,mission,end,proposer,replanner)
            return self.report(key)
        finally:
            with self.db:
                self.db.execute("UPDATE controls SET owner=NULL,expires=NULL WHERE mission=? AND owner=?", (key,token))
