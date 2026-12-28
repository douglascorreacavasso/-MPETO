"""D10: estimativa descritiva por escopo completo e capacidade, só recibos verificados."""
import json, math
from jsonschema.exceptions import ValidationError
from datetime import datetime
from .core import command_matches, verified, TERMINAL, _normalize
from .protocolo import digest
from .portfolio import key_for

def install(db):
    db.execute("""CREATE TABLE IF NOT EXISTS duration_samples(
        scope TEXT NOT NULL, mission TEXT NOT NULL, task TEXT NOT NULL,
        capability TEXT NOT NULL, millis INTEGER NOT NULL,
        PRIMARY KEY(scope,mission,task))""")

def capture(db,impeto,mission):
    key=key_for(mission);scope=digest(mission["scope"])
    rows=impeto.db.execute("""SELECT t.body,t.receipt,j.command,j.evidence FROM tasks t JOIN journal j
      ON t.mission=j.mission AND t.id=j.task WHERE t.mission=? AND t.state='succeeded'""",(key,))
    for body,r,c,e in rows:
        try:
            task=_normalize(body);cmd,receipt,evidence=map(json.loads,(c,r,e))
            if not command_matches(mission,task,cmd) or not verified(cmd,receipt,evidence,task):continue
            start=datetime.fromisoformat(receipt["started_at"]);end=datetime.fromisoformat(receipt["ended_at"])
            duration=(end-start).total_seconds()
            if not 0<=duration<=cmd["timeout_seconds"]:continue
            ms=max(1,math.ceil(duration*1000))
        except (ValidationError,ValueError,TypeError,KeyError,OverflowError,AttributeError):continue
        db.execute("INSERT OR IGNORE INTO duration_samples VALUES(?,?,?,?,?)",(scope,key,task["id"],task["capability"],ms))

def per_capability(db,mission,cap,fallback):
    # Últimas 64 amostras locais; p75 empírico, mínimo 3 e piso de um segundo.
    vals=[r[0] for r in db.execute("""SELECT millis FROM duration_samples WHERE scope=? AND capability=?
         ORDER BY rowid DESC LIMIT 64""",(digest(mission["scope"]),cap))]
    if len(vals)<3:return fallback,False,len(vals)
    vals.sort()
    return max(1,math.ceil(vals[math.ceil(.75*len(vals))-1]/1000)),True,len(vals)

def estimate_seconds(port,mission,report,fallback):
    if report["status"] in {"completed","cancelled","closed_incomplete"}:return 0,0
    samples=0;total=0
    key=key_for(mission)
    rows=port.impeto.db.execute("SELECT body,state FROM tasks WHERE mission=?",(key,)).fetchall()
    for body,state in rows:
        if state in TERMINAL:continue
        seconds,learned,_=per_capability(port.db,mission,_normalize(body)["capability"],fallback)
        total+=seconds;samples+=int(learned)
    if report.get("discovery"):
        total+=max(0,mission["budget"]["max_tasks"]-len(rows))*fallback
    return total,samples
