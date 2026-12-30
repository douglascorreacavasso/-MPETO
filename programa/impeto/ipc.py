"""Cliente D4 para workers confiáveis escolhidos pelo operador. Sem shell/rede."""
import subprocess
import sys
from pathlib import Path
from .protocolo import canonical,digest,validate
from .wire import MAX_WIRE,load,request,correlated
from .goal_logic import goal_conflict
from .proof import receipt_correlated, verified_observation, unverified_outcome_valid

MODULES={"exegese":"exegese.worker","executor":"executor_universal.worker"}
BOOT="import runpy,sys; p,m=sys.argv[1:3]; sys.path.insert(0,p); sys.argv=[m]+sys.argv[3:]; runpy.run_module(m,run_name='__main__')"

class LocalWorker:
    def __init__(self,service,program_dir,config_path,mission,*,timeout=40):
        if service not in MODULES or type(timeout) not in (int,float) or not 0<timeout<=60:
            raise ValueError("worker ou timeout inválido")
        validate("mission",mission)
        self.service=service
        self.program=Path(program_dir).resolve(strict=True)
        self.config=Path(config_path).resolve(strict=True)
        self.mission=__import__("json").loads(canonical(mission))
        self.timeout=timeout

    def call(self,op,args):
        req=request(self.mission,self.service,op,args)
        raw=canonical(req).encode()
        if len(raw)>MAX_WIRE:raise ValueError("pedido grande demais")
        argv=[sys.executable,"-I","-c",BOOT,str(self.program),MODULES[self.service],"--config",str(self.config)]
        try:
            out=subprocess.run(argv,input=raw,stdout=subprocess.PIPE,stderr=subprocess.PIPE,
                               cwd=self.program,timeout=self.timeout,check=False)
        except subprocess.TimeoutExpired as exc: raise TimeoutError("prazo do worker excedido") from exc
        except OSError as exc: raise ConnectionError("worker indisponível no ambiente local") from exc
        if out.returncode!=0:raise ConnectionError("worker não confirmou pedido")
        # Worker confiável é limitado; recusa resposta maior, malformada ou divergente.
        return correlated(req,load(out.stdout))

    def catalog(self):
        data=self.call("catalog",{})
        if set(data)!={"catalog"} or not isinstance(data["catalog"],dict):raise ValueError("catálogo inválido")
        return data["catalog"]

    def translate(self,mission,task_id,instruction,depends_on=()):
        if digest(mission)!=digest(self.mission):raise PermissionError("missão divergente")
        if (not isinstance(depends_on,(list,tuple)) or len(depends_on)>32
            or not all(isinstance(d,str) for d in depends_on)):
            raise ValueError("dependências exigem lista ou tupla de IDs")
        data=self.call("translate",{"task_id":task_id,"instruction":instruction,"depends_on":list(depends_on)})
        if set(data)!={"command"}:raise ValueError("comando ausente")
        c=data["command"];validate("command",c)
        if c["mission_id"]!=mission["mission_id"] or c["scope"]!=mission["scope"] or c["task_id"]!=task_id:
            raise ValueError("comando não correlacionado")
        return c

    def preview_sequence(self,mission,task_ids,instruction):
        """Consulta apenas; não altera o DAG autorizado nem despacha comandos."""
        if self.service!="exegese" or digest(mission)!=digest(self.mission):
            raise PermissionError("serviço ou missão divergente")
        if type(task_ids) is not list or len(set(task_ids))!=len(task_ids):
            raise ValueError("IDs inválidos")
        data=self.call("translate",{"mode":"sequence","task_ids":task_ids,"instruction":instruction})
        if set(data)!={"commands"} or type(data["commands"]) is not list or len(data["commands"])!=len(task_ids):
            raise ValueError("sequência ausente ou divergente")
        for i,c in enumerate(data["commands"]):
            validate("command",c)
            if (c["mission_id"]!=mission["mission_id"] or c["scope"]!=mission["scope"]
                or c["task_id"]!=task_ids[i] or c["depends_on"]!=([] if i==0 else [task_ids[i-1]])):
                raise ValueError("sequência não correlacionada")
        return data["commands"]

    def preview_dag(self,mission,steps):
        if self.service!="exegese" or digest(mission)!=digest(self.mission):
            raise PermissionError("serviço ou missão divergente")
        if type(steps) is not list or not steps or not all(type(s) is dict and set(s)=={"task_id","instruction","depends_on"} for s in steps):
            raise ValueError("passos inválidos")
        data=self.call("translate",{"mode":"dag","steps":steps})
        if set(data)!={"commands"} or type(data["commands"]) is not list or len(data["commands"])!=len(steps):
            raise ValueError("proposta divergente")
        for step,c in zip(steps,data["commands"]):
            validate("command",c)
            if (c["scope"]!=mission["scope"] or c["mission_id"]!=mission["mission_id"]
                or c["task_id"]!=step["task_id"] or c["depends_on"]!=sorted(step["depends_on"])):
                raise ValueError("proposta não correlacionada")
        return data["commands"]

    def resolve_reference(self,mission,impeto,task_id,query):
        """Consulta de referência informativa, vinculada ao journal local confiável."""
        import re
        from .core import NAME
        if self.service!="exegese" or digest(mission)!=digest(self.mission):raise PermissionError("missão divergente")
        if (type(query) is not dict or set(query)!={"mode","value"} or query["mode"] not in ("exact","prefix")
            or not isinstance(query["value"],str) or not NAME.fullmatch(query["value"])):
            raise ValueError("consulta inválida")
        proof=impeto.reference_evidence(mission,task_id)
        data=self.call("translate",{"mode":"resolve_reference",**proof,"query":query})
        value=query["value"].casefold()
        expected=[x for x in proof["evidence"]["entries"] if NAME.fullmatch(x) and
                  (x.casefold()==value if query["mode"]=="exact" else x.casefold().startswith(value))]
        status="unique" if len(expected)==1 else "ambiguous" if expected else "missing"
        if data!={"status":status,"candidates":expected,"evidence_sha256":digest(proof["evidence"])}:
            raise ValueError("referência divergente da evidência")
        return data

    def revalidate_reference(self,previous_mission,previous_task,mission,task,impeto,query,*,selected=None):
        """D12: consulta dois journals locais; nova missão já concluída e mesmo escopo."""
        from .core import NAME
        if (self.service!="exegese" or digest(mission)!=digest(self.mission) or
            previous_mission["scope"]!=mission["scope"] or previous_mission["mission_id"]==mission["mission_id"]):
            raise PermissionError("nova missão independente no mesmo escopo exigida")
        if (type(query) is not dict or set(query)!={"mode","value"} or query["mode"] not in ("exact","prefix")
            or not isinstance(query["value"],str) or not NAME.fullmatch(query["value"])):
            raise ValueError("consulta inválida")
        old=impeto.reference_evidence(previous_mission,previous_task)
        new=impeto.reference_evidence(mission,task)
        def choices(proof,q):
            v=q["value"].casefold()
            return [x for x in proof["evidence"]["entries"] if NAME.fullmatch(x) and
                    (x.casefold()==v if q["mode"]=="exact" else x.casefold().startswith(v))]
        before=choices(old,query)
        if selected is not None and (not isinstance(selected,str) or selected not in before):
            raise PermissionError("seleção não pertence à evidência anterior")
        choice=selected if selected is not None else before[0] if len(before)==1 else None
        after=choices(new,query if choice is None else {"mode":"exact","value":choice})
        status=(("clarification_required" if before else "previous_missing") if choice is None else
                "confirmed" if after==[choice] else "ambiguous" if len(after)>1 else "changed" if after else "missing")
        expected={"status":status,"selected":choice,"previous_candidates":before,"current_candidates":after,
                  "previous_evidence_sha256":digest(old["evidence"]),"current_evidence_sha256":digest(new["evidence"]),"authority":False}
        data=self.call("translate",{"mode":"revalidate_reference","previous_mission":previous_mission,
            "previous_proof":old,"current_proof":new,"query":query,"selected":selected})
        if data!=expected or data.get("authority") is not False:raise ValueError("revalidação divergente")
        return expected

    def compare_content(self,previous_mission,previous_task,mission,task,impeto):
        """Compara hashes verificados de missões distintas, sem autoridade."""
        if (self.service!="exegese" or digest(mission)!=digest(self.mission) or
            previous_mission["scope"]!=mission["scope"] or previous_mission["mission_id"]==mission["mission_id"]):
            raise PermissionError("nova missão independente no mesmo escopo exigida")
        old=impeto.content_evidence(previous_mission,previous_task)
        new=impeto.content_evidence(mission,task)
        def fingerprint(proof):
            e=proof["evidence"]
            return {**e,"evidence_sha256":digest(e)}
        a,b=fingerprint(old),fingerprint(new)
        expected={"status":"same_content" if a["sha256"]==b["sha256"] and a["bytes"]==b["bytes"] else "different_content",
                  "same_name":a["path"]==b["path"],"previous":a,"current":b,"physical_identity_proven":False,"authority":False}
        data=self.call("translate",{"mode":"compare_content","previous_mission":previous_mission,
                    "previous_proof":old,"current_proof":new})
        if data!=expected or any(data.get(k) is not False for k in ("physical_identity_proven","authority")):
            raise ValueError("comparação divergente")
        return expected

    def seed_choices(self,mission):
        if self.service!="exegese" or digest(mission)!=digest(self.mission):raise PermissionError("missão divergente")
        expected=[i for i,c in enumerate(mission["criteria"],1) if c["predicate_id"]=="files.list.contains_any"]
        data=self.call("translate",{"mode":"seed_choices"})
        if (set(data)!={"choices"} or type(data["choices"]) is not list or
            any(type(i) is not int for i in data["choices"]) or data["choices"]!=expected):
            raise ValueError("escolhas divergentes")
        return expected

    def diagnose_objective(self,mission,*,list_first=False,seed_index=None):
        """Diagnóstico correlacionado, informativo; nunca corrige a missão."""
        if self.service!="exegese" or digest(mission)!=digest(self.mission):
            raise PermissionError("serviço ou missão divergente")
        if type(list_first) is not bool:raise ValueError("política inválida")
        if seed_index is not None and (type(seed_index) is not int or not list_first or seed_index not in self.seed_choices(mission)):
            raise ValueError("seed inválido")
        args={"mode":"diagnose_objective","list_first":list_first}
        if seed_index is not None:args["seed_index"]=seed_index
        data=self.call("translate",args)
        codes={"budget_exceeded","list_seed_ambiguous","unsupported_predicate","missing_fields",
               "invalid_fields","unexpected_fields","capability_unavailable","contradictory_criteria"}
        fields={"path","needle","bytes","min_words","min_lines","min_count","sha256","max_bytes"}
        if (set(data)!={"ready","issues"} or type(data["ready"]) is not bool or type(data["issues"]) is not list
            or data["ready"]!= (not data["issues"]) or len(data["issues"])>4*len(mission["criteria"])+2):
            raise ValueError("diagnóstico inválido")
        seen=set()
        for issue in data["issues"]:
            if (type(issue) is not dict or set(issue)!={"criterion_index","code","fields"}
                or type(issue["criterion_index"]) is not int or not 0<=issue["criterion_index"]<=len(mission["criteria"])
                or type(issue["code"]) is not str or issue["code"] not in codes or type(issue["fields"]) is not list
                or not all(type(f) is str and f in fields for f in issue["fields"])
                or issue["fields"]!=sorted(set(issue["fields"]))):
                raise ValueError("diagnóstico não correlacionado")
            idx,code=issue["criterion_index"],issue["code"]
            if ((idx==0)!=(code in {"budget_exceeded","list_seed_ambiguous"})
                or bool(issue["fields"])!=(code in {"missing_fields","invalid_fields"}) or (idx,code) in seen):
                raise ValueError("diagnóstico inconsistente")
            seen.add((idx,code))
        # D16: validar a contradição calculada, não apenas aceitar um código.
        conflicts={idx for idx,code in seen if code=="contradictory_criteria"}
        if conflicts or data["ready"]:
            try:expected=goal_conflict(mission["criteria"])
            except (KeyError,TypeError,ValueError) as exc:raise ValueError("diagnóstico inconsistente") from exc
            if conflicts!=set(expected or ()) or (conflicts and len(conflicts)!=len(seen)):
                raise ValueError("contradição divergente do objetivo")
        return data

    def preview_objective(self,mission,*,list_first=False,seed_index=None):
        """Prévia automaticamente derivada de critérios, sem aprovação/execução."""
        if self.service!="exegese" or digest(mission)!=digest(self.mission):
            raise PermissionError("serviço ou missão divergente")
        if type(list_first) is not bool:raise ValueError("política inválida")
        args={"mode":"objective","list_first":list_first}
        if seed_index is not None:
            if type(seed_index) is not int or not list_first or seed_index not in self.seed_choices(mission):raise ValueError("seed inválido")
            args["seed_index"]=seed_index
        data=self.call("translate",args)
        cs=data.get("commands")
        if set(data)!={"commands"} or type(cs) is not list or len(cs)!=len(mission["criteria"]):
            raise ValueError("proposta divergente")
        seeds=[f"task-{i:03d}" for i,criterion in enumerate(mission["criteria"],1) if criterion["predicate_id"]=="files.list.contains_any"]
        if seed_index is not None:seeds=[f"task-{seed_index:03d}"]
        if list_first and len(seeds)!=1:raise ValueError("listagem ambígua")
        for i,c in enumerate(cs,1):
            validate("command",c)
            tid=f"task-{i:03d}"
            deps=seeds if list_first and tid!=seeds[0] else []
            if c["scope"]!=mission["scope"] or c["mission_id"]!=mission["mission_id"] or c["task_id"]!=tid or c["depends_on"]!=deps:
                raise ValueError("proposta não correlacionada")
        # A prévia precisa representar os critérios locais, não só IDs válidos.
        # Mesmo assim, ela ainda não autoriza registro nem execução.
        from .core import plan,command_matches
        tasks=plan(mission,dependencies={c["task_id"]:c["depends_on"] for c in cs})
        if any(not command_matches(mission,t,c) for t,c in zip(tasks,cs)):
            raise ValueError("proposta diverge dos critérios autorizados")
        return cs

    def _entry(self,op,cmd):
        validate("command",cmd)
        data=self.call(op,{"command":cmd})
        if set(data)!={"entry"}:raise ValueError("resposta inválida")
        entry=data["entry"]
        if entry is None and op=="lookup":return None
        if not isinstance(entry,dict) or set(entry)!={"receipt","evidence"}:raise ValueError("recibo ausente")
        r,e=entry["receipt"],entry["evidence"];validate("result",r)
        if (not receipt_correlated(cmd,r) or not (verified_observation(cmd,r,e)
                if r["status"]=="succeeded" else unverified_outcome_valid(r,e))):
            raise ValueError("recibo não correlacionado ou prova incoerente")
        return r,e

    def execute(self,cmd):return self._entry("execute",cmd)
    def lookup(self,cmd):return self._entry("lookup",cmd)
