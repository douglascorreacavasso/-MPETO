"""Cliente D4 para workers confiáveis escolhidos pelo operador. Sem shell/rede."""
import subprocess
import sys
from pathlib import Path
from .protocolo import canonical,digest,validate
from .wire import MAX_WIRE,load,request,correlated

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
        if out.returncode!=0:raise ConnectionError("worker não confirmou pedido")
        # Worker confiável é limitado; recusa resposta maior, malformada ou divergente.
        return correlated(req,load(out.stdout))

    def catalog(self):
        data=self.call("catalog",{})
        if set(data)!={"catalog"} or not isinstance(data["catalog"],dict):raise ValueError("catálogo inválido")
        return data["catalog"]

    def translate(self,mission,task_id,instruction,depends_on=()):
        if digest(mission)!=digest(self.mission):raise PermissionError("missão divergente")
        data=self.call("translate",{"task_id":task_id,"instruction":instruction,"depends_on":list(depends_on)})
        if set(data)!={"command"}:raise ValueError("comando ausente")
        c=data["command"];validate("command",c)
        if c["mission_id"]!=mission["mission_id"] or c["scope"]!=mission["scope"] or c["task_id"]!=task_id:
            raise ValueError("comando não correlacionado")
        return c

    def _entry(self,op,cmd):
        validate("command",cmd)
        data=self.call(op,{"command":cmd})
        if set(data)!={"entry"}:raise ValueError("resposta inválida")
        entry=data["entry"]
        if entry is None and op=="lookup":return None
        if not isinstance(entry,dict) or set(entry)!={"receipt","evidence"}:raise ValueError("recibo ausente")
        r,e=entry["receipt"],entry["evidence"];validate("result",r)
        if r["command_sha256"]!=digest(cmd) or any(r[k]!=cmd[k] for k in ("command_id","mission_id","task_id","scope")):
            raise ValueError("recibo não correlacionado")
        return r,e

    def execute(self,cmd):return self._entry("execute",cmd)
    def lookup(self,cmd):return self._entry("lookup",cmd)
