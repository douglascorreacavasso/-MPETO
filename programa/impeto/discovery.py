"""Expansão limitada de uma meta de busca por conteúdo, com propostas não autoritativas."""
import json
import re
import time
from .protocolo import canonical,digest

NAME = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,79}\Z")
SEED = "task-001"
SEARCH = "files.locate_sha256"
TEXT_SEARCH = "files.locate_text"
LINE_SEARCH = "files.locate_lines"

def search_spec(mission):
    criteria=mission["criteria"]
    located=[c for c in criteria if c["predicate_id"] in (SEARCH,TEXT_SEARCH,LINE_SEARCH)]
    if not located:return None
    if len(criteria)!=1:raise ValueError("busca dinâmica exige um único critério")
    pred=located[0]["predicate_id"];a=located[0]["arguments"]
    if (type(a.get("max_candidates")) is not int or not 1<=a["max_candidates"]<=49
        or 1+a["max_candidates"]>mission["budget"]["max_tasks"]):
        raise ValueError("limite de candidatos inválido / orçamento insuficiente")
    if pred==SEARCH:
        if set(a)!={"sha256","max_candidates"} or not isinstance(a["sha256"],str) or not re.fullmatch("[a-f0-9]{64}",a["sha256"]):
            raise ValueError("digest inválido")
        capability="files.sha256";goal=a["sha256"]
    elif pred==LINE_SEARCH:
        if (set(a)!={"min_lines","max_candidates","wave_size"} or type(a["min_lines"]) is not int
            or not 1<=a["min_lines"]<=1048576 or type(a["wave_size"]) is not int
            or not 1<=a["wave_size"]<=a["max_candidates"]):
            raise ValueError("critério de linhas ou onda inválido")
        capability="files.line_count";goal=digest([pred,a["min_lines"]])
    else:
        if (set(a)!={"needle","min_count","max_candidates"} or not isinstance(a["needle"],str)
            or not 1<=len(a["needle"])<=80 or not a["needle"].isprintable() or '"' in a["needle"]
            or not a["needle"].strip() or type(a["min_count"]) is not int or not 1<=a["min_count"]<=1048576):
            raise ValueError("critério textual inválido")
        capability="files.text_count";goal=digest([pred,a["needle"],a["min_count"]])
    if not {"files.list",capability}<=set(mission["allowed_capabilities"]) or "read_only" not in mission["allowed_effects"]:
        raise PermissionError("busca exige listagem e capacidade autorizada")
    return {**a,"capability":capability,"goal_sha256":goal}

def matches(spec,evidence):
    if spec["capability"]=="files.line_count":
        return type(evidence.get("lines")) is int and evidence["lines"]>=spec["min_lines"]
    return (evidence.get("sha256")==spec["sha256"] if spec["capability"]=="files.sha256"
            else type(evidence.get("matches")) is int and evidence["matches"]>=spec["min_count"])

def candidate_task(spec,tid,name):
    if spec["capability"]=="files.sha256":
        instruction="calcular sha256 de "+name
        criterion={"predicate_id":"files.sha256.verified","arguments":{"path":name}}
    elif spec["capability"]=="files.line_count":
        instruction="contar linhas de "+name
        criterion={"predicate_id":"files.line_count.observed","arguments":{"path":name,"min_lines":0}}
    else:
        instruction='contar ocorrências de "'+spec["needle"]+'" em '+name
        criterion={"predicate_id":"files.text_count.observed","arguments":{"path":name,"needle":spec["needle"],"min_count":0}}
    return {"id":tid,"instruction":instruction,"capability":spec["capability"],"criterion":criterion,"depends_on":[SEED],"priority":0}

def discovery_seed():
    return {"predicate_id":"files.list.contains_any","arguments":{"min_count":1}}

def rank_candidates(entries, proposer=None):
    """Aceita somente permutação exata dos nomes elegíveis; não autoriza ação."""
    names = sorted(n for n in entries if NAME.fullmatch(n))
    if proposer is None or not names:
        return names, "deterministic"
    try:
        proposed = proposer(tuple(names))
        if (type(proposed) is list and len(proposed) == len(names) and
            all(type(n) is str for n in proposed) and set(proposed) == set(names)):
            return proposed.copy(), "proposal_accepted"
    except Exception:
        pass
    return names, "proposal_rejected"

def reorder_remaining(names, replanner):
    """Não toca no prefixo já avaliado; fallback conserva a fila anterior."""
    try:
        out=replanner(tuple(names))
        if (type(out) is list and len(out)==len(names)
            and all(type(n) is str for n in out) and set(out)==set(names)):
            return out.copy(),"proposal_accepted"
    except Exception:pass
    return list(names),"proposal_rejected"

def settle_observed(db, key, mission):
    """Reduz somente provas já comprometidas, na transação do chamador.
    Não materializa candidatos, consulta workers ou reabre fases terminais.
    """
    spec = search_spec(mission)
    if spec is None:
        return
    phase = db.execute("SELECT phase FROM discovery WHERE mission=?", (key,)).fetchone()[0]
    if phase == "discovering":
        seed = db.execute("""SELECT t.state,j.evidence,j.reason FROM tasks t JOIN journal j ON t.mission=j.mission AND t.id=j.task
            WHERE t.mission=? AND t.id=?""", (key, SEED)).fetchone()
        if seed[0] in {"failed","blocked","uncertain","cancelled"}:
            empty = (seed[0]=="failed" and seed[1] is not None
                     and seed[2]=="observação válida; critério não satisfeito"
                     and json.loads(seed[1])=={"entries":[]})
            phase = "cancelled" if seed[0]=="cancelled" else "exhausted" if empty else "blocked"
            db.execute("UPDATE discovery SET phase=? WHERE mission=?",(phase,key))
        return
    if phase != "candidates":
        return
    rows = db.execute("""SELECT t.id,t.state,j.evidence FROM tasks t JOIN journal j
             ON t.mission=j.mission AND t.id=j.task WHERE t.mission=? AND t.id<>? ORDER BY t.id""",(key,SEED)).fetchall()
    found = next(((tid,json.loads(ev)["path"]) for tid,state,ev in rows
                  if state=="succeeded" and ev and matches(spec,json.loads(ev))),None)
    if found:
        db.execute("""UPDATE journal SET reason='alternativa dispensada: alvo localizado' WHERE mission=? AND task IN
                     (SELECT id FROM tasks WHERE mission=? AND state='pending')""",(key,key))
        db.execute("UPDATE tasks SET state='skipped' WHERE mission=? AND state='pending'",(key,))
        db.execute("UPDATE discovery SET phase='matched',found_task=?,found_path=? WHERE mission=?",(*found,key))
        return
    if not rows or not all(state in {"succeeded","failed","blocked","uncertain","cancelled","skipped"} for _,state,_ in rows):
        return
    pool=db.execute("SELECT names,cursor FROM discovery_pool WHERE mission=?",(key,)).fetchone()
    if pool is not None and pool[1]<len(json.loads(pool[0])):
        return
    # A prova cobre apenas a seleção, nunca a raiz inteira.
    terminal_phase = "exhausted" if all(state=="succeeded" and ev for _,state,ev in rows) else "blocked"
    db.execute("UPDATE discovery SET phase=? WHERE mission=? AND phase='candidates'",(terminal_phase,key))


def expand(impeto, key, token, mission, end, proposer=None, replanner=None):
    """Reduz provas confirmadas; só materializa sob lease, prazo e stop válidos."""
    spec = search_spec(mission)
    if spec is None:
        return
    db = impeto.db
    with db:
        impeto._fence(key,token)
        settle_observed(db,key,mission)
    phase = db.execute("SELECT phase FROM discovery WHERE mission=?", (key,)).fetchone()[0]
    if phase == "discovering":
        seed = db.execute("""SELECT t.state,j.evidence FROM tasks t JOIN journal j ON t.mission=j.mission AND t.id=j.task
            WHERE t.mission=? AND t.id=?""", (key, SEED)).fetchone()
        if seed[0] != "succeeded":
            return
        if time.time()>=end or db.execute("SELECT cancelled FROM controls WHERE mission=?",(key,)).fetchone()[0]:
            return
        entries = json.loads(seed[1])["entries"]
        candidates, source = rank_candidates(entries, proposer)
        selected = candidates[:spec["max_candidates"]]
        with db:
            impeto._fence(key,token)
            if time.time() >= end or db.execute("SELECT cancelled FROM controls WHERE mission=?", (key,)).fetchone()[0]:
                return
            if "wave_size" in spec:
                db.execute("INSERT INTO discovery_pool VALUES(?,?,?)",(key,canonical(selected),min(len(selected),spec["wave_size"])))
                selected_now=selected[:spec["wave_size"]]
            else:
                selected_now=selected
            for i,name in enumerate(selected_now,2):
                tid = f"task-{i:03d}"
                task = candidate_task(spec,tid,name)
                db.execute("INSERT INTO tasks VALUES(?,?,?,'pending',NULL)",(key,tid,canonical(task)))
                db.execute("INSERT INTO journal (mission,task) VALUES(?,?)",(key,tid))
            db.execute("""UPDATE discovery SET phase=?,eligible=?,selected=?,proposal=?
                          WHERE mission=? AND phase='discovering'""",
                       ("candidates" if selected else "exhausted",len(candidates),len(selected),source,key))
        return
    if phase != "candidates":
        return
    rows = db.execute("SELECT state FROM tasks WHERE mission=? AND id<>?",(key,SEED)).fetchall()
    if not rows or not all(state in {"succeeded","failed","blocked","uncertain","cancelled","skipped"} for state, in rows):
        return
    # Se settle_observed deixou a fase aberta, resta uma onda não materializada.
    pool=db.execute("SELECT names,cursor FROM discovery_pool WHERE mission=?",(key,)).fetchone()
    if pool is None:
        return
    names,cursor=json.loads(pool[0]),pool[1]
    if cursor>=len(names) or time.time()>=end or db.execute("SELECT cancelled FROM controls WHERE mission=?",(key,)).fetchone()[0]:
        return
    proposed=None
    if replanner is not None and len(names)-cursor>1:
        tail,source=reorder_remaining(names[cursor:],replanner)
        proposed=(names[:cursor]+tail,source)
    with db:
        impeto._fence(key,token)
        if time.time()>=end or db.execute("SELECT cancelled FROM controls WHERE mission=?",(key,)).fetchone()[0]:
            return
        if proposed is not None:
            names,source=proposed
            db.execute("INSERT INTO discovery_replans VALUES(?,?,?,?)",(key,cursor,source,digest(names[cursor:])))
        next_cursor=min(len(names),cursor+spec["wave_size"])
        for i in range(cursor,next_cursor):
            tid=f"task-{i+2:03d}"
            db.execute("INSERT INTO tasks VALUES(?,?,?,'pending',NULL)",(key,tid,canonical(candidate_task(spec,tid,names[i]))))
            db.execute("INSERT INTO journal (mission,task) VALUES(?,?)",(key,tid))
        db.execute("UPDATE discovery_pool SET names=?,cursor=? WHERE mission=?",(canonical(names),next_cursor,key))
