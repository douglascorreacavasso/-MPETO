"""D23: eventos com os três processos reais. Só fixtures locais e read-only."""
import argparse
import json
import os
import tempfile
import threading
import time
from contextlib import ExitStack
from pathlib import Path

from triade_d22_lab import (BASE, PEERS, RAW, Impeto, LeaseBusy, LocalWorker, Portfolio,
    mission, select_profile, require, denied, write_json, rows, peer_snapshot,
    key_for, verified_observation, states)
from impeto.events import EventSupervisor
from impeto.local_service import LocalEventService
from impeto.service_panel import ServicePanel

SOURCE="lab-local"
KIND="fixture-ready"

def signal_policy(ticks,chunk=1,max_events=2):
    return {"mode":"signal","source":SOURCE,"event_type":KIND,"max_events":max_events,
            "tick_limit":ticks,"chunk_ticks":chunk,"quantum":1}

class Fixture:
    def __init__(self,p,profile,tag,size):
        p.mkdir()
        self.p=p.resolve(strict=True);self.adapter=select_profile(profile)
        self.m=mission();self.m["mission_id"]="d23-"+tag
        self.m["criteria"]=self.m["criteria"][:size]
        self.m["allowed_capabilities"]=sorted({c["predicate_id"].rsplit(".",1)[0] for c in self.m["criteria"]})
        self.m["budget"]["max_tasks"]=size
        self.size=size
        self.root=self.p/"root";self.root.mkdir();self.root=self.root.resolve(strict=True)
        (self.root/"a.txt").write_bytes(RAW);(self.root/"b.txt").write_bytes(b"outside grant")
        cfg={"mission":self.m,"db":str(self.p/"e.db"),"root":str(self.root)}
        if profile=="windows":
            import sys
            sys.path.insert(0,str(PEERS/"EXECUTOR-UNIVERSAL/programa"))
            from executor_universal.windows_native import NativeWindows
            native=NativeWindows();h,info=native.open_root(str(self.root))
            try:cfg["windows_candidate"]={"approved":True,"root_identity":list(info.identity)}
            finally:native.close(h)
        else:cfg["strict_static"]=True
        ec=self.p/"e.json";xc=self.p/"x.json";write_json(ec,cfg)
        self.e=LocalWorker("executor",PEERS/"EXECUTOR-UNIVERSAL/programa",ec,self.m)
        require(set(self.e.catalog())==set(self.m["allowed_capabilities"]),"catálogo divergente")
        write_json(xc,{"mission":self.m,"db":str(self.p/"x.db"),"catalog":self.e.catalog()})
        self.x=LocalWorker("exegese",PEERS/"EXEGESE/programa",xc,self.m)
        self.trace={"translate":[],"execute":[],"lookup":[]}
        self.key=key_for(self.m)
        self.i=None;self.port=None
        self.open()
        try:
            require(self.x.diagnose_objective(self.m)["ready"],"diagnóstico não pronto")
            self.commands=self.x.preview_objective(self.m)
            self.i.register_proposal(self.m,self.commands,approved=True)
            self.port.register("p",[self.m],approved=True,policy={"max_steps":size,"weights":[1]})
            require(rows(self.p/"e.db","SELECT count(*) FROM receipts")==[(0,)] and not (self.p/"x.db").exists(),"prévia produziu efeito")
        except BaseException:
            self.close();raise

    def open(self):
        self.i=Impeto(self.p/"i.db")
        try:self.port=Portfolio(self.p/"port.db",self.i);self.b=EventSupervisor(self.port)
        except BaseException:self.i.close();raise

    def close(self):
        if self.port is not None:self.port.close();self.port=None
        if self.i is not None:self.i.close();self.i=None

    def signal(self,rule,event):
        return self.b.signal(rule,event,source=SOURCE,event_type=KIND)

    def services(self,m,after=None):
        require(m==self.m,"missão divergente")
        def translate(m,tid,*deps):
            require(tid not in self.trace["translate"],"tradução repetida")
            self.trace["translate"].append(tid)
            return self.x.translate(m,tid,*deps)
        def execute(c):
            tid=c["task_id"];require(tid not in self.trace["execute"],"despacho repetido")
            self.trace["execute"].append(tid)
            r=self.e.execute(c)
            require(r[0]["adapter_id"]==self.adapter and verified_observation(c,*r),"prova divergente")
            if after:after(c,r)
            return r
        def lookup(c):
            self.trace["lookup"].append(c["task_id"])
            return self.e.lookup(c)
        return translate,execute,lookup

    def factory(self,after=None):
        def make():
            i=Impeto(self.p/"i.db")
            try:
                port=Portfolio(self.p/"port.db",i)
                try:b=EventSupervisor(port)
                except BaseException:port.close();raise
            except BaseException:i.close();raise
            return b,lambda m:self.services(m,after),lambda:(port.close(),i.close())
        return make

    def service(self,rule,*,max_polls=20,interval_ms=15):
        s=LocalEventService(self.p/"service.db","s")
        s.configure(self.b,rule,approved=True,max_polls=max_polls,interval_ms=interval_ms)
        return s

    def check(self,n,*,cancelled=False):
        r=self.i.report(self.key)
        states(r,["succeeded"]*n+["cancelled" if cancelled else "pending"]*(self.size-n),
               [1]*n+[0]*(self.size-n))
        require(self.trace["translate"]==self.trace["execute"]==[f"task-{i:03d}" for i in range(1,n+1)],"despacho/tradução divergente")
        require(len(peer_snapshot(self.p)["receipts"])==len(peer_snapshot(self.p)["interpretations"])==n,
                "contagem divergente")
        for cmd,t in zip(self.commands[:n],r["tasks"][:n]):
            rr,ev=self.e.lookup(cmd)
            require(rr==t["receipt"] and verified_observation(cmd,rr,ev),"journal sem prova correspondente")
        require((self.root/"a.txt").read_bytes()==RAW and (self.root/"b.txt").read_bytes()==b"outside grant","fixture alterada")
        pr=self.port.report("p")
        require((pr["budget"]["reserved_steps"],pr["budget"]["inflight"])==(n,None),"orçamento divergente")
        require(rows(self.p/"i.db","SELECT count(*) FROM journal")==[(self.size,)],"journal divergente")
        return {"receipts":n,"interpretations":n,"journal":self.size,"reserved_steps":n,
                "status":pr["status"],"files_unchanged":True}


def join(s,expected):
    r=s.join(90)
    if r["state"]=="running":
        s.stop(approved=True);s.join(60)
        raise AssertionError("serviço excedeu prazo de bancada")
    require(r["state"]==expected,"serviço não atingiu estado esperado: "+str(r))
    return r


def signal_pause_resume(f):
    b=f.b
    denied(lambda:b.arm("r","p",signal_policy(f.size)))
    b.arm("r","p",signal_policy(f.size),approved=True)
    no=b.poll("r",lambda _:require(False,"sem sinal"))
    require(no["events"]==[] and no["portfolio"]["budget"]["reserved_steps"]==0,"admissão sem evento")
    denied(lambda:b.signal("r","wrong",source="other",event_type=KIND))
    denied(lambda:b.signal("r","wrong",source=SOURCE,event_type="other"))
    require(f.signal("r","ready") and not f.signal("r","ready"),"deduplicação")
    require(f.signal("r","queued"),"fila secundária")
    denied(lambda:f.signal("r","over-quota"))
    s=f.service("r")
    reached=threading.Event();release=threading.Event()
    def after(cmd,_):
        if cmd["task_id"]=="task-001":
            reached.set();require(release.wait(30),"parada não liberou bancada")
    denied(lambda:s.start(f.factory()))
    s.start(f.factory(after),approved=True)
    try:
        require(reached.wait(30),"primeiro recibo não alcançado")
        panel=ServicePanel(f.p/"service.db","s")
        snap=panel.snapshot()
        require(snap["state"]=="running" and snap["polls"]==1,"painel não reflete geração ativa")
        denied(lambda:panel.control("stop",snap["revision"]))
        stopped=panel.control("stop",snap["revision"],approved=True)
        require(stopped["stop_requested"],"parada não solicitada")
        denied(lambda:panel.control("stop",snap["revision"],approved=True),LeaseBusy)
        denied(lambda:LocalEventService(f.p/"service.db","s").start(f.factory(),approved=True),LeaseBusy)
    finally:release.set()
    r=join(s,"stopped");require(r["polls"]==1,"pause executou poll extra")
    f.check(1)
    first=peer_snapshot(f.p)
    old=b.report("r")["events"][0]["activation_id"]
    f.close();f.open()
    s2=LocalEventService(f.p/"service.db","s")
    denied(lambda:s2.start(f.factory(),approved=True))
    s2.start(f.factory(),approved=True,resume=True);r=join(s2,"finished")
    result=f.check(f.size)
    b=f.b;events=b.report("r")["events"]
    require(r["polls"]==f.size and events[0]["activation_id"]==old and all(e["state"]=="closed" for e in events),"retomada/fechamento divergente")
    after=peer_snapshot(f.p);require(all(row in after[k] for k in first for row in first[k]),"histórico regravado")
    require(rows(f.p/"port.db","SELECT count(*) FROM activations")==[(1,)],"evento extra ativou carteira terminal")
    require(len(ServicePanel(f.p/"service.db","s").snapshot()["recent_controls"])==1,"auditoria painel divergente")
    return {**result,"polls":r["polls"],"duplicate_dedup":True,"panel_pause":True,"same_activation":True,"queued_terminal_closed":True}

def clock_once(f):
    b=f.b
    due=int(time.time())+2
    b.arm("r","p",{"mode":"clock","not_before":due,"max_events":1,"tick_limit":f.size,"quantum":1,"chunk_ticks":1},approved=True)
    r=b.poll("r",lambda _:require(False,"relógio antecipado"))
    require(r["events"]==[],"evento antecipado")
    s=f.service("r",max_polls=80,interval_ms=50)
    s.start(f.factory(),approved=True)
    r=join(s,"finished")
    result=f.check(f.size)
    event=b.report("r")["events"]
    require(len(event)==1 and event[0]["id"]=="clock-once" and event[0]["state"]=="closed" and event[0]["accepted_at"]>=due,"relógio divergente")
    b.poll("r",lambda _:require(False,"relógio repetido"))
    return {**result,"polls":r["polls"],"clock_once":True,"not_before_respected":True}

def revoke_during_tick(f):
    b=f.b;b.arm("r","p",signal_policy(f.size,chunk=f.size),approved=True)
    require(f.signal("r","ready") and f.signal("r","queued"),"fila não preparada")
    def revoke(cmd,_):
        if cmd["task_id"]=="task-001":
            r=b.revoke("r",approved=True)
            require(r["portfolio"]["budget"]["inflight"] is not None and r["events"][0]["state"]=="running" and r["events"][1]["state"]=="revoked","reserva admitida foi encerrada")
    r=b.poll("r",lambda m:f.services(m,revoke))
    f.check(1)
    require(all(e["state"]=="revoked" for e in r["events"]) and "active_activation" not in r["portfolio"],"evento revogado não reconciliado")
    first=peer_snapshot(f.p)
    denied(lambda:f.signal("r","new"))
    b.poll("r",lambda _:require(False,"regra revogada admitiu tarefa"))
    b.arm("new","p",signal_policy(f.size,chunk=f.size),approved=True);f.signal("new","approved")
    r=b.poll("new",f.services)
    result=f.check(f.size)
    require(r["events"][0]["state"]=="closed" and "active_activation" not in r["portfolio"],"nova regra não fechou sessão")
    after=peer_snapshot(f.p);require(all(row in after[k] for k in first for row in first[k]),"histórico alterado")
    return {**result,"admitted_before_revoke":1,"new_reservations_after_revoke":0,"revoked_events":2,"new_rule_completed":True}

def cancel_during_tick(f):
    b=f.b;b.arm("r","p",signal_policy(f.size,chunk=f.size),approved=True)
    f.signal("r","ready")
    def cancel(cmd,_):
        if cmd["task_id"]=="task-001":
            denied(lambda:f.port.cancel("p"))
            r=f.port.cancel("p",approved=True)
            require(r["supervision"]["cancellation_pending"] and r["budget"]["inflight"],"cancelamento confundiu prova em curso")
    r=b.poll("r",lambda m:f.services(m,cancel))
    result=f.check(1,cancelled=True)
    require(r["portfolio"]["status"]=="cancelled" and r["events"][0]["state"]=="closed" and r["events"][0]["reason"]=="cancelled","cancelamento sem fechamento")
    require("active_activation" not in r["portfolio"] and not r["portfolio"]["supervision"]["cancellation_pending"],"controle não encerrado")
    b.poll("r",lambda _:require(False,"cancelado"))
    return {**result,"preserved_verified_receipts":1,"cancelled_tasks":f.size-1,"no_new_dispatch_after_cancel":True}

def run_lab(profile,*,approved=False):
    if approved is not True:raise PermissionError("use --allow-lab")
    adapter=select_profile(profile)
    scenarios={}
    with tempfile.TemporaryDirectory(prefix="triade-d23-") as tmp:
        p=Path(tmp).resolve(strict=True)
        for name,n,fn in (("signal_pause_resume",8,signal_pause_resume),("clock_once",3,clock_once),
                          ("revoke_during_tick",3,revoke_during_tick),("cancel_during_tick",3,cancel_during_tick)):
            f=Fixture(p/name,profile,name.replace("_","-"),n)
            try:scenarios[name]=fn(f)
            except Exception:
                # Somente fixtures: diagnóstico da primeira falha, sem retry e
                # sem mudar a decisão do motor ou o teste de estados.
                import sys
                report=f.i.report(f.key)
                print(json.dumps({"scenario":name,"status":report["status"],
                     "task_states":[{"id":t["id"],"state":t["state"],"reason":t["reason"],
                                     "attempts":t["attempts"]} for t in report["tasks"]],
                     "trace":f.trace,"portfolio":f.port.report("p")["status"],
                     "service":LocalEventService(f.p/"service.db","s").report() if (f.p/"service.db").exists() else None},
                     ensure_ascii=True,sort_keys=True),file=sys.stderr,flush=True)
                raise
            finally:f.close()
    return {"executed":True,"platform":os.name,"adapter":adapter,"scenarios":scenarios,
            "receipts":sum(s["receipts"] for s in scenarios.values()),"authorized_criteria":17,
            "cancelled_tasks":2,"reserved_steps":sum(s["reserved_steps"] for s in scenarios.values()),
            "no_reexecution":True,"homologated":False}

def main():
    p=argparse.ArgumentParser();p.add_argument("--allow-lab",action="store_true")
    p.add_argument("--profile",required=True,choices=("windows","posix"));a=p.parse_args()
    try:result=run_lab(a.profile,approved=a.allow_lab)
    except (PermissionError,RuntimeError) as exc:
        print(json.dumps({"executed":False,"reason":str(exc),"homologated":False}));return 2
    print(json.dumps(result,ensure_ascii=True,sort_keys=True));return 0

if __name__=="__main__":raise SystemExit(main())
