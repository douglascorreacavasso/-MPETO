"""Motor de metas finitas, estado durável e verificação de critérios D1."""
import json
import re
import sqlite3
import time
from .protocolo import canonical, digest, validate

def plan(mission):
    validate("mission", mission)
    tasks = []
    for index, criterion in enumerate(mission["criteria"]):
        pred, args = criterion["predicate_id"], criterion["arguments"]
        if pred == "files.list.contains_any" and set(args) == {"min_count"} and type(args["min_count"]) is int and 1 <= args["min_count"] <= 50:
            instruction, cap = "listar arquivos", "files.list"
        elif pred == "files.sha256.verified" and set(args) == {"path"} and isinstance(args["path"], str) and re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,79}", args["path"]):
            instruction, cap = "calcular sha256 de " + args["path"], "files.sha256"
        else:
            raise ValueError("critério sem método D1: " + pred)
        if cap not in mission["allowed_capabilities"] or "read_only" not in mission["allowed_effects"]:
            raise PermissionError("critério fora das capacidades autorizadas")
        tasks.append({"id": f"task-{index+1:03d}", "instruction": instruction, "capability": cap, "criterion": criterion})
    if len(tasks) > mission["budget"]["max_tasks"]:
        raise ValueError("lista ultrapassa orçamento")
    return tasks

def verified(cmd, receipt, evidence, task):
    validate("result", receipt)
    for key in ("command_id", "mission_id", "task_id", "scope"):
        if receipt[key] != cmd[key]:
            return False
    if (receipt["fixture"] or receipt["status"] != "succeeded" or
        receipt["command_sha256"] != digest(cmd) or receipt["verification"]["verifier"] != cmd["verifier"] or
        not isinstance(evidence, dict)):
        return False
    h = digest(evidence)
    v = receipt["verification"]
    if (v.get("evidence_sha256") != h or
        v["checks"] != [{"predicate_id": cmd["verifier"], "passed": True, "evidence_ref": "sha256:" + h}]):
        return False
    args = task["criterion"]["arguments"]
    if task["capability"] == "files.list":
        items = evidence.get("entries")
        return (set(evidence) == {"entries"} and isinstance(items, list) and
                all(isinstance(n, str) for n in items) and items == sorted(set(items)) and
                args["min_count"] <= len(items) <= cmd["inputs"]["max_entries"])
    return (set(evidence) == {"path", "sha256", "bytes"} and evidence["path"] == args["path"] and
            isinstance(evidence["sha256"], str) and bool(re.fullmatch("[a-f0-9]{64}", evidence["sha256"])) and
            type(evidence["bytes"]) is int and 0 <= evidence["bytes"] <= 1048576)

class Impeto:
    def __init__(self, db_path):
        self.db = sqlite3.connect(db_path)
        self.db.executescript("""
            CREATE TABLE IF NOT EXISTS missions (id TEXT PRIMARY KEY, body TEXT NOT NULL, started REAL);
            CREATE TABLE IF NOT EXISTS tasks (mission TEXT NOT NULL, id TEXT NOT NULL, body TEXT NOT NULL, state TEXT NOT NULL, receipt TEXT, PRIMARY KEY(mission,id));
        """)
        self.db.commit()

    def close(self):
        self.db.close()

    def register(self, mission):
        tasks = plan(mission)
        key = digest([mission["scope"], mission["mission_id"]])
        body = canonical(mission)
        with self.db:
            self.db.execute("INSERT OR IGNORE INTO missions VALUES(?,?,NULL)", (key, body))
            if self.db.execute("SELECT body FROM missions WHERE id=?", (key,)).fetchone()[0] != body:
                raise ValueError("missão imutável após registro")
            for t in tasks:
                self.db.execute("INSERT OR IGNORE INTO tasks VALUES(?,?,?,'pending',NULL)", (key,t["id"],canonical(t)))
        return key

    def report(self, key):
        rows = self.db.execute("SELECT id,state,receipt FROM tasks WHERE mission=? ORDER BY id",(key,)).fetchall()
        if not rows:
            raise KeyError("missão não encontrada")
        states = [r[1] for r in rows]
        status = ("completed" if all(s == "succeeded" for s in states) else
                  "closed_incomplete" if all(s in ("succeeded","failed","blocked") for s in states) else "paused")
        return {"status":status, "tasks":[{"id":i,"state":s,"receipt":json.loads(r) if r else None} for i,s,r in rows]}

    def run(self, mission, interpret, execute, *, resume=False, max_steps=None):
        # D1: processo único, callbacks locais confiáveis; uma rodada finita.
        key = self.register(mission)
        if max_steps is not None and (type(max_steps) is not int or max_steps < 1):
            raise ValueError("max_steps inválido")
        current = self.report(key)
        if current["status"] != "paused":
            return current
        with self.db:
            start = self.db.execute("SELECT started FROM missions WHERE id=?", (key,)).fetchone()[0]
            if start is not None and not resume:
                raise PermissionError("retomada exige ativação explícita")
            if start is None:
                start = time.time()
                self.db.execute("UPDATE missions SET started=? WHERE id=?", (start,key))
        end = start + mission["budget"]["max_duration_seconds"]
        rows = self.db.execute("SELECT id,body FROM tasks WHERE mission=? AND state='pending' ORDER BY id",(key,)).fetchall()
        for step, (tid, body) in enumerate(rows):
            if max_steps is not None and step >= max_steps:
                break
            if time.time() >= end:
                with self.db:
                    self.db.execute("UPDATE tasks SET state='blocked' WHERE mission=? AND state='pending'",(key,))
                break
            task = json.loads(body)
            receipt = None
            try:
                cmd = interpret(mission, tid, task["instruction"])
                validate("command", cmd)
                # Não aceitar um comando diferente do plano.
                if (cmd["mission_id"] != mission["mission_id"] or cmd["task_id"] != tid or cmd["scope"] != mission["scope"] or
                    cmd["capability"] != task["capability"] or cmd["effect_class"] != "read_only" or cmd["depends_on"] or
                    (cmd["capability"] == "files.sha256" and cmd["inputs"] != {"path": task["criterion"]["arguments"]["path"]}) or
                    (cmd["capability"] == "files.list" and cmd["inputs"] != {"path": ".", "max_entries": 50})):
                    raise ValueError("comando divergente do plano")
                receipt, evidence = execute(cmd)
                state = "succeeded" if time.time() < end and verified(cmd, receipt, evidence, task) else "failed"
            except Exception:
                # Uma tarefa não deve impedir as independentes; nenhum sucesso fictício.
                receipt, state = None, "failed"
            with self.db:
                self.db.execute("UPDATE tasks SET state=?,receipt=? WHERE mission=? AND id=? AND state='pending'",
                    (state,canonical(receipt) if state == "succeeded" else None,key,tid))
        return self.report(key)
