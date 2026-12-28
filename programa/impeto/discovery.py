"""Expansão limitada de uma meta de busca por conteúdo, com propostas não autoritativas."""
import json
import re
import time
from .protocolo import canonical

NAME = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,79}\Z")
SEED = "task-001"
SEARCH = "files.locate_sha256"

def search_spec(mission):
    criteria = mission["criteria"]
    located = [c for c in criteria if c["predicate_id"] == SEARCH]
    if not located:
        return None
    if len(criteria) != 1:
        raise ValueError("busca dinâmica D3 exige um único critério")
    args = located[0]["arguments"]
    if (set(args) != {"sha256","max_candidates"} or not isinstance(args["sha256"], str) or
        not re.fullmatch("[a-f0-9]{64}", args["sha256"]) or type(args["max_candidates"]) is not int or
        not 1 <= args["max_candidates"] <= 49 or 1+args["max_candidates"] > mission["budget"]["max_tasks"]):
        raise ValueError("digest ou limite de candidatos inválido / orçamento insuficiente")
    if not {"files.list", "files.sha256"} <= set(mission["allowed_capabilities"]) or "read_only" not in mission["allowed_effects"]:
        raise PermissionError("busca exige listagem e SHA-256 autorizados")
    return args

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

def expand(impeto, key, token, mission, end, proposer=None):
    """Tick transacional de expansão/redução, reaproveitando o journal D2."""
    spec = search_spec(mission)
    if spec is None:
        return
    db = impeto.db
    phase = db.execute("SELECT phase FROM discovery WHERE mission=?", (key,)).fetchone()[0]
    if phase == "discovering":
        seed = db.execute("""SELECT t.state,j.evidence FROM tasks t JOIN journal j ON t.mission=j.mission AND t.id=j.task
            WHERE t.mission=? AND t.id=?""", (key, SEED)).fetchone()
        if seed[0] != "succeeded":
            if seed[0] in {"failed","blocked","uncertain","cancelled"}:
                with db:
                    impeto._fence(key,token)
                    db.execute("UPDATE discovery SET phase=? WHERE mission=?",("cancelled" if seed[0]=="cancelled" else "exhausted",key))
            return
        entries = json.loads(seed[1])["entries"]
        candidates, source = rank_candidates(entries, proposer)
        selected = candidates[:spec["max_candidates"]]
        with db:
            impeto._fence(key,token)
            if time.time() >= end or db.execute("SELECT cancelled FROM controls WHERE mission=?", (key,)).fetchone()[0]:
                return
            for i,name in enumerate(selected,2):
                tid = f"task-{i:03d}"
                task = {"id":tid,"instruction":"calcular sha256 de "+name,"capability":"files.sha256",
                        "criterion":{"predicate_id":"files.sha256.verified","arguments":{"path":name}},
                        "depends_on":[SEED],"priority":0}
                db.execute("INSERT INTO tasks VALUES(?,?,?,'pending',NULL)",(key,tid,canonical(task)))
                db.execute("INSERT INTO journal (mission,task) VALUES(?,?)",(key,tid))
            db.execute("""UPDATE discovery SET phase=?,eligible=?,selected=?,proposal=?
                          WHERE mission=? AND phase='discovering'""",
                       ("candidates" if selected else "exhausted",len(candidates),len(selected),source,key))
    # Só evidências já conferidas pelo validador D2 contam; observação não igual
    # ao digest é alternativa descartada, mesmo se a leitura foi bem-sucedida.
    phase = db.execute("SELECT phase FROM discovery WHERE mission=?", (key,)).fetchone()[0]
    if phase != "candidates":
        return
    rows = db.execute("""SELECT t.id,t.state,j.evidence FROM tasks t JOIN journal j
             ON t.mission=j.mission AND t.id=j.task WHERE t.mission=? AND t.id<>? ORDER BY t.id""",(key,SEED)).fetchall()
    found = next(((tid,json.loads(ev)["path"]) for tid,state,ev in rows
                  if state=="succeeded" and ev and json.loads(ev).get("sha256")==spec["sha256"]),None)
    if found:
        with db:
            impeto._fence(key,token)
            db.execute("""UPDATE journal SET reason='alternativa dispensada: alvo localizado' WHERE mission=? AND task IN
                         (SELECT id FROM tasks WHERE mission=? AND state='pending')""",(key,key))
            db.execute("UPDATE tasks SET state='skipped' WHERE mission=? AND state='pending'",(key,))
            db.execute("UPDATE discovery SET phase='matched',found_task=?,found_path=? WHERE mission=?",(*found,key))
    elif rows and all(state in {"succeeded","failed","blocked","uncertain","cancelled","skipped"} for _,state,_ in rows):
        with db:
            impeto._fence(key,token)
            db.execute("UPDATE discovery SET phase='exhausted' WHERE mission=? AND phase='candidates'",(key,))
