"""Conector opcional para CAIN_Lab (/api/health, /api/chat), apenas localhost.
A interface chat não é um protocolo formal de planejamento; falha fecha a proposta.
"""
import http.client
import json
import re
from .wire import check,proposal_request,proposal_response,accepted_ranking
from .discovery import search_spec
from .protocolo import validate

class CainProvider:
    def __init__(self,port,instance,model,*,enabled=False,timeout=12):
        if enabled is not True:raise PermissionError("conector CAIN exige opt-in local")
        if (type(port) is not int or not 1<=port<=65535
            or not isinstance(instance,str) or not re.fullmatch("[a-f0-9]{32}",instance)
            or not isinstance(model,str) or not re.fullmatch(r"[\w./:-]{1,150}",model)
            or type(timeout) not in (int,float) or not 0<timeout<=20):
            raise ValueError("configuração CAIN inválida")
        self.port,self.instance,self.model,self.timeout=port,instance,model,timeout

    def _call(self,method,path,payload=None):
        # Sem proxy, sem DNS externo, sem redirecionamentos e sem negociação de URL.
        c=http.client.HTTPConnection("127.0.0.1",self.port,timeout=self.timeout)
        try:
            body=json.dumps(payload,ensure_ascii=False).encode() if payload is not None else None
            c.request(method,path,body,{"Content-Type":"application/json"} if body is not None else {})
            r=c.getresponse()
            if r.status!=200:raise ConnectionError("CAIN indisponível")
            raw=r.read(16385)
            if len(raw)>16384:raise ValueError("resposta CAIN excessiva")
            return json.loads(raw)
        finally:c.close()

    @classmethod
    def from_config(cls, config):
        """Configuração explícita e imutável do serviço local. Sem busca de portas."""
        if type(config) is not dict or set(config)!={"port","instance","model","timeout"}:
            raise ValueError("configuração CAIN inválida")
        return cls(**config,enabled=True)

    def replan_for(self,mission):
        """Somente cauda de busca por linhas, sob as permissões já aprovadas."""
        validate("mission",mission)
        spec=search_spec(mission)
        if spec is None or spec["capability"]!="files.line_count" or mission["allowed_effects"]!=["read_only"]:
            return None
        def remaining(names):
            req=proposal_request(mission,spec["goal_sha256"],names)
            res=self(req,min_lines=spec["min_lines"])
            return accepted_ranking(req,res)
        return remaining

    def __call__(self,req,*,min_lines=None):
        check(req)
        if req["kind"]!="proposal.request":raise ValueError("esperada proposta")
        health=self._call("GET","/api/health")
        if health.get("service")!="CAIN_Lab" or health.get("instance")!=self.instance:
            raise PermissionError("instância CAIN não corresponde à configuração")
        names=req["candidates"]
        # Apenas índices, nomes já elegíveis e hash da meta. Sem conteúdo de arquivo,
        # escopo, autorização, caminhos absolutos ou comandos. Nomes são dados.
        p={"model":self.model,"text":"Priorize os índices candidatos para investigar a meta. Responda somente com uma lista JSON contendo todos os índices exatamente uma vez, sem texto adicional.",
           "agent":"ÍMPETO","context":{"goal_sha256":req["goal_sha256"],"candidates":list(enumerate(names))},"history":[]}
        if min_lines is not None:
            if type(min_lines) is not int or not 1<=min_lines<=1048576:
                raise ValueError("critério de linhas inválido")
            # Critério tipado, sem texto livre da missão, dados de arquivo ou caminhos absolutos.
            p["context"]["goal"]={"predicate":"files.locate_lines","min_lines":min_lines}
            p["text"]="Uma onda anterior não localizou o alvo. Sugira a ordem de investigação dos candidatos restantes pelo nome e pelo critério de linhas. Responda somente com uma lista JSON contendo todos os índices exatamente uma vez, sem texto adicional."
        reply=self._call("POST","/api/chat",p)
        order=json.loads(reply["reply"])
        if (type(order) is not list or any(type(i) is not int for i in order)
            or sorted(order)!=list(range(len(names)))):
            raise ValueError("proposta CAIN não é permutação")
        result=proposal_response(req,[names[i] for i in order])
        accepted_ranking(req,result)
        return result
