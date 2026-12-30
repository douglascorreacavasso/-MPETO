"""D27: servidor CAIN real (somente Ollama simulado), GerenteHost e tríade.
Nunca abre memória real. D28 adiciona opt-in de busca nativa Windows.
"""
import argparse
import hashlib
import importlib
import json
import os
import sys
import tempfile
import threading
from pathlib import Path
from unittest.mock import patch
from triade_d22_lab import BASE,PEERS,Impeto,Portfolio,LocalWorker,key_for,rows,write_json,verified_observation,require,denied
from triade_d23_lab import join
from impeto.cain import CainProvider
from impeto.events import EventSupervisor
from impeto.gerente import GerenteHost,SOURCE,EVENT_TYPE
from impeto.local_service import LocalEventService
from impeto.protocolo import canonical

CAIN_COMMIT="98346ff39b085ac3a330559a832c376478271951"
CAIN_BLOBS={"server.py":"fd2eae00e98d2309fa9dd92a0e04d53d86f5dbc3",
            "cognitive_store.py":"6219d09469928c436b678e4f30697c8d80ccdd74"}
def blob(p):
    raw=p.read_bytes()
    return hashlib.sha1(b"blob "+str(len(raw)).encode()+b"\0"+raw).hexdigest()
def mission(tag):
    m=json.loads((BASE/"exemplos/mission.json").read_text(encoding="utf-8"))
    m["mission_id"]="d27-"+tag
    m["objective"]="Localizar arquivo de fixture com pelo menos três linhas, sem alterar arquivos."
    m["criteria"]=[{"predicate_id":"files.locate_lines","arguments":{"min_lines":3,"max_candidates":4,"wave_size":1}}]
    m["allowed_capabilities"]=["files.list","files.line_count"]
    m["budget"].update(max_tasks=5,max_attempts_per_task=1,max_duration_seconds=120)
    return m
def pedido():
    return {"titulo":"Localizar fixture","nome":"localizar","linguagem":"python",
            "arquivo":"localizar.py","o_que_fazer":"Encontrar evidência do critério",
            "pronto_quando":["localizada por recibo"],"teste":["verificar linhas"],"interface":[],
            "texto_do_doug":"Localizar fixture","origem":"bancada D27","programa":"fixture","prioridade":10}

class ModelDouble:
    def __init__(self):self.seen=[];self.answer="[1,0,2]"
    def __call__(self,path,payload=None,timeout=100):
        require(path=="/api/chat","rota do modelo divergente")
        msg=json.loads(payload["messages"][1]["content"])
        ctx=msg["contexto"]
        require(set(ctx)=={"goal_sha256","candidates","goal"},"dados não autorizados enviados")
        require(ctx["goal"]=={"predicate":"files.locate_lines","min_lines":3},"meta tipada divergente")
        require(msg["histórico"]==[] and msg["entidade"]=="ÍMPETO","histórico/entidade divergente")
        self.seen.append(ctx["candidates"])
        return {"message":{"content":self.answer}}

def scenario(p,cfg,model,tag,*,pause=False,expected=4,source="proposal_rejected",native_windows=False):
    p.mkdir();root=p/"root";root.mkdir()
    fixtures={"a.txt":b"one\n","b.txt":b"one\ntwo\n","c.txt":b"one\ntwo\nthree\n","d.txt":b"four\n"}
    for n,data in fixtures.items():(root/n).write_bytes(data)
    m=mission(tag);key=key_for(m)
    config={"mission":m,"db":str(p/"e.db"),"root":str(root)}
    adapter="posix-readonly-d8"
    if native_windows:
        require(os.name=="nt","bancada D28 requer Windows nativo")
        root=root.resolve(strict=True);config["root"]=str(root)
        sys.path.insert(0,str(PEERS/"EXECUTOR-UNIVERSAL/programa"))
        try:
            from executor_universal.windows_native import NativeWindows
            native=NativeWindows();h,info=native.open_root(str(root),listing=True)
            try:config["windows_candidate"]={"approved":True,"root_identity":list(info.identity),"profile":"dynamic-d28"}
            finally:native.close(h)
        finally:sys.path.pop(0)
        adapter="windows-readonly-d28-candidate"
    write_json(p/"e.json",config)
    e=LocalWorker("executor",PEERS/"EXECUTOR-UNIVERSAL/programa",p/"e.json",m)
    require(set(e.catalog())==set(m["allowed_capabilities"]),"catálogo dinâmico não disponível")
    write_json(p/"x.json",{"mission":m,"db":str(p/"x.db"),"catalog":e.catalog()})
    x=LocalWorker("exegese",PEERS/"EXEGESE/programa",p/"x.json",m)
    trace=[];reached=threading.Event();release=threading.Event()
    def services(q):
        require(q==m,"escopo divergente")
        def execute(c):
            tid=c["task_id"]
            require(tid not in [t[0] for t in trace],"reexecução")
            result=e.execute(c)
            require(result[0]["adapter_id"]==adapter and verified_observation(c,*result),"prova não verificada")
            trace.append((tid,c["inputs"].get("path"),result[0]["receipt_id"]))
            if pause and tid=="task-002":
                reached.set();require(release.wait(20),"pausa excedeu prazo")
            return result
        return x.translate,execute,e.lookup
    def factory():
        i=Impeto(p/"i.db");port=Portfolio(p/"port.db",i)
        return EventSupervisor(port),services,lambda:(port.close(),i.close())
    broker,_,close=factory()
    try:
        broker.port.register("p",[m],approved=True,policy={"max_steps":5,"weights":[1]})
        broker.arm("gerente","p",{"mode":"signal","source":SOURCE,"event_type":EVENT_TYPE,"max_events":1,
                                  "tick_limit":5,"quantum":1,"chunk_ticks":1},approved=True)
        s=LocalEventService(p/"service.db","s")
        s.configure(broker,"gerente",approved=True,interval_ms=15,max_polls=10,cain=cfg)
        host=GerenteHost(s,factory,pedido(),m,approved=True)
        review=host.review();before=len(model.seen)
        require(review["service_config"].get("cain")==cfg,"revisão sem configuração")
        denied(lambda:host.confirm("divergente",approved=True))
        require(host.status()["event"]["status"]=="not_admitted" and len(model.seen)==before,"proposta antes da admissão")
        admission=host.confirm(review["revision"],approved=True)
        require(admission["admission"]["accepted"],"evento ausente")
        if pause:
            try:
                require(reached.wait(30),"primeira onda não alcançada")
                s.stop(approved=True)
            finally:release.set()
            join(s,"stopped")
            require(len(trace)==2,"pausa despachou tarefa adicional")
            old=broker.report("gerente")["events"][0]["activation_id"]
            old_receipts=rows(p/"e.db","SELECT * FROM receipts ORDER BY id")
            s=LocalEventService(p/"service.db","s")
            s.start(factory,approved=True,resume=True);join(s,"finished")
            require(broker.report("gerente")["events"][0]["activation_id"]==old,"nova ativação")
            require(all(r in rows(p/"e.db","SELECT * FROM receipts ORDER BY id") for r in old_receipts),"recibos regravados")
        else:join(s,"finished")
        r=host.status()["event"]["mission"]["report"]
        require((r["status"],r["discovery"]["found_path"])==("completed","c.txt"),"missão não cumprida")
        require(len(trace)==expected and len(rows(p/"e.db","SELECT * FROM receipts"))==expected
                and len(rows(p/"x.db","SELECT * FROM interpretations"))==expected,"recibos/traduções divergentes")
        pr=broker.report("gerente")["portfolio"]
        require(pr["budget"]["reserved_steps"]==expected and pr["budget"]["inflight"] is None,"orçamento divergente")
        require(len(rows(p/"port.db","SELECT * FROM activations"))==1,"ativações divergentes")
        sources=[x["source"] for x in r["discovery"]["replans"]]
        require(sources==([] if source is None else [source]*(expected-2)),"auditoria divergente")
        require(all((root/n).read_bytes()==v for n,v in fixtures.items()),"fixtures alteradas")
        return {"scenario":tag,"status":r["status"],"found":r["discovery"]["found_path"],
                "receipts":expected,"translations":expected,"reserved_steps":expected,
                "model_queries":len(model.seen)-before,"replan_sources":sources,"paths":[t[1] for t in trace],
                "pause_resume":pause,"files_unchanged":True,"adapter":adapter}
    finally:release.set();close()

def run(source,transport_only=False,native_windows=False):
    if native_windows and (transport_only or os.name!="nt"):raise RuntimeError("perfil D28 exige Windows nativo completo")
    with tempfile.TemporaryDirectory(prefix="triade-d27-") as td:
        p=Path(td);target=p/"source";target.mkdir()
        for name,sha in CAIN_BLOBS.items():
            require(blob(source/name)==sha,"fonte CAIN divergente")
            (target/name).write_bytes((source/name).read_bytes())
        sys.path.insert(0,str(target))
        try:server=importlib.import_module("server")
        finally:sys.path.pop(0)
        model=ModelDouble()
        with patch.object(server,"DATA",p/"isolated-no-user-data"),patch.object(server,"ollama",model),patch.object(server.Handler,"log_message",lambda *a:None):
            http=server.make_server();worker=threading.Thread(target=http.serve_forever,daemon=True);worker.start()
            config={"port":http.server_port,"instance":http.instance_id,"model":"fixture-model","timeout":3}
            try:
                if transport_only:
                    provider=CainProvider.from_config(config);replan=provider.replan_for(mission("transport"))
                    require(replan(("b.txt","c.txt","d.txt"))==["c.txt","b.txt","d.txt"],"transporte recusa proposta válida")
                    model.answer='["../../outside",0,1]'
                    denied(lambda:replan(("b.txt","c.txt","d.txt")),ValueError)
                    invalid=CainProvider.from_config({**config,"instance":"0"*32})
                    denied(lambda:invalid.replan_for(mission("transport"))(("b.txt","c.txt","d.txt")))
                    result={"transport_only":True,"real_cain_http":True,"ranking_accepted":True,"injection_rejected":True,"instance_mismatch_rejected":True}
                else:
                    require(os.name=="posix" or native_windows,"perfil de busca nativa não selecionado")
                    valid=scenario(p/"valid",config,model,"valid",pause=True,expected=3,source="proposal_accepted",native_windows=native_windows)
                    require(valid["model_queries"]==1 and model.seen[0]==[[0,"b.txt"],[1,"c.txt"],[2,"d.txt"]],"CAIN viu prefixo/cauda errados")
                    model.answer='["../../outside",0,1]'
                    bad=scenario(p/"bad",config,model,"invalid",native_windows=native_windows)
                    require(bad["model_queries"]==2,"proposta inválida não exercitada")
                    wrong=scenario(p/"wrong",{**config,"instance":"0"*32},model,"wrong-instance",native_windows=native_windows)
                    require(wrong["model_queries"]==0,"instância divergente consultou o modelo")
                    server.LOCK.acquire()
                    try:busy=scenario(p/"busy",config,model,"busy",native_windows=native_windows)
                    finally:server.LOCK.release()
                    require(busy["model_queries"]==0,"modelo ocupado foi invocado")
                    off=scenario(p/"off",None,model,"disabled",source=None,native_windows=native_windows)
                    require(off["model_queries"]==0,"sem opt-in houve consulta")
                    result={"transport_only":False,"real_cain_http":True,"scenarios":[valid,bad,wrong,busy,off]}
                require(not server.DATA.exists(),"memória CAIN gravada")
                return {**result,"platform":os.name,"cain_commit":CAIN_COMMIT,"cain_blobs":CAIN_BLOBS,
                        "ollama_simulated":True,"cain_memory_unchanged":True,"homologated":False}
            finally:http.shutdown();http.server_close();worker.join(5)
if __name__=="__main__":
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--allow-lab",action="store_true");cli.add_argument("--cain-dir",type=Path,required=True)
    cli.add_argument("--transport-only",action="store_true")
    cli.add_argument("--native-windows",action="store_true")
    args=cli.parse_args()
    if not args.allow_lab:cli.error("bancada explícita exigida")
    print(json.dumps(run(args.cain_dir,args.transport_only,args.native_windows),ensure_ascii=False,indent=2))
