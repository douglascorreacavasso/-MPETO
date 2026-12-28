"""Aprendizado tabular mínimo por observação comprovada; banco exclusivo do ÍMPETO."""
import json
import sqlite3
from fractions import Fraction
from .core import command_matches,verified
from .discovery import search_spec,matches
from .protocolo import canonical,digest,validate
from .wire import check,proposal_request,proposal_response,accepted_ranking

def partition(mission):
    validate("mission",mission)
    s=mission["scope"]
    return digest([s["receptor_id"],s["project_id"],s["scope_ref"]])

def mission_key(mission):
    return digest([mission["scope"],mission["mission_id"]])

class ExperienceBook:
    def __init__(self,db_path):
        self.db=sqlite3.connect(db_path)
        self.db.executescript("""
        CREATE TABLE IF NOT EXISTS feedback (mission TEXT NOT NULL,task TEXT NOT NULL,partition TEXT NOT NULL,
            goal TEXT NOT NULL,candidate TEXT NOT NULL,matched INTEGER NOT NULL,body TEXT NOT NULL,PRIMARY KEY(mission,task));
        CREATE INDEX IF NOT EXISTS feedback_context ON feedback(partition,goal,candidate);
        CREATE TABLE IF NOT EXISTS proposal_log (request TEXT PRIMARY KEY,mission TEXT NOT NULL,source TEXT NOT NULL,ranking_hash TEXT NOT NULL);
        """)
        self.db.commit()

    def close(self):self.db.close()

    def capture(self,impeto,mission):
        """Revalida journal e recibos; nunca registra skipped/failed ou proposição."""
        spec=search_spec(mission)
        if spec is None:return 0
        key=mission_key(mission)
        row=impeto.db.execute("SELECT body FROM missions WHERE id=?",(key,)).fetchone()
        if row is None or row[0]!=canonical(mission):raise PermissionError("missão não comprovada no journal")
        rows=impeto.db.execute("""SELECT t.id,t.body,t.receipt,j.command,j.evidence
            FROM tasks t JOIN journal j ON t.mission=j.mission AND t.id=j.task
            WHERE t.mission=? AND t.id<>'task-001' AND t.state='succeeded' ORDER BY t.id""",(key,)).fetchall()
        made=0
        with self.db:
            for tid,body,receipt,command,evidence in rows:
                try:
                    t,r,c,e=map(json.loads,(body,receipt,command,evidence))
                    if (c["task_id"]!=tid or c["capability"]!=spec["capability"] or
                        not command_matches(mission,t,c) or not verified(c,r,e,t)):
                        continue
                    value=check({"schema_version":"1.0.0","kind":"experience.feedback",
                                 "partition_sha256":partition(mission),"mission_key":key,"task_id":tid,
                                 "goal_sha256":spec["goal_sha256"],"candidate_sha256":digest(e["path"]),
                                 "command_sha256":digest(c),"evidence_sha256":digest(e),
                                 "matched":matches(spec,e)})
                except Exception:
                    continue
                serialized=canonical(value)
                prior=self.db.execute("SELECT body FROM feedback WHERE mission=? AND task=?",(key,tid)).fetchone()
                if prior is not None:
                    if prior[0]!=serialized:raise ValueError("feedback anterior divergente")
                    continue
                self.db.execute("INSERT INTO feedback VALUES(?,?,?,?,?,?,?)",(key,tid,value["partition_sha256"],
                    value["goal_sha256"],value["candidate_sha256"],int(value["matched"]),serialized))
                made+=1
        return made

    def stats(self,mission,candidates):
        spec=search_spec(mission)
        if spec is None:raise ValueError("experiência somente para metas de busca")
        context=partition(mission)
        out={}
        for n in candidates:
            total,hits=self.db.execute("SELECT count(*),coalesce(sum(matched),0) FROM feedback WHERE partition=? AND goal=? AND candidate=?",
                (context,spec["goal_sha256"],digest(n))).fetchone()
            out[n]=(total,hits)
        return out

    def propose(self,mission,candidates,provider=None):
        """Prioridade empírica; fornecedor opcional recebe apenas envelope de proposta."""
        spec=search_spec(mission)
        if spec is None:raise ValueError("meta não suportada")
        q=proposal_request(mission,spec["goal_sha256"],candidates)
        stats=self.stats(mission,q["candidates"])
        if any(total for total,_ in stats.values()):
            # Suavização de Laplace (hit+1)/(observações+2); ordem lexical nos empates.
            ranked=sorted(q["candidates"],key=lambda n:(-Fraction(stats[n][1]+1,stats[n][0]+2),n))
            source="experience"
        elif provider is not None:
            try:
                ranked=accepted_ranking(q,provider(json.loads(canonical(q))))
                source="provider"
            except Exception:
                ranked=sorted(q["candidates"]);source="provider_rejected"
        else:
            ranked=sorted(q["candidates"]);source="deterministic"
        res=proposal_response(q,ranked)
        with self.db:
            self.db.execute("INSERT INTO proposal_log VALUES(?,?,?,?)",
                (q["request_id"],mission_key(mission),source,digest(res["ranking"])))
        return accepted_ranking(q,res),source

    def run(self,impeto,mission,interpret,execute,*,provider=None,replan_provider=None,**options):
        """Opt-in de experiência; mecanismo continua subordinado ao executor e critério."""
        if "proposer" in options or "replanner" in options:raise ValueError("use provider de envelope D4")
        used=[]
        captured=0
        def propose(names):
            ranking,source=self.propose(mission,names,provider)
            used.append(source)
            return ranking
        def replan(names):
            # Registrar observação da onda antes de consultar alternativas restantes.
            nonlocal captured
            captured+=self.capture(impeto,mission)
            ranking,source=self.propose(mission,names,replan_provider)
            if source=="provider_rejected":raise ValueError("proposta de replanejamento recusada")
            return ranking
        report=impeto.run(mission,interpret,execute,
                          replanner=replan if replan_provider is not None else None,
                          proposer=propose if search_spec(mission) is not None else None,**options)
        count=captured+self.capture(impeto,mission)
        report["experience"]={"feedback_added":count,"ranking_source":used[-1] if used else None}
        return report

    def portfolio_replanner(self,impeto,provider=None):
        """Fábrica replan_for: opção local, contexto isolado por missão, nunca autoriza.
        Cada onda captura evidências verificadas; capture a missão final após a carteira.
        """
        def factory(mission):
            if search_spec(mission) is None:return None
            def propose_remaining(names):
                self.capture(impeto,mission)
                ranking,source=self.propose(mission,names,provider)
                if source=="provider_rejected":raise ValueError("proposta de cauda recusada")
                return ranking
            return propose_remaining
        return factory
