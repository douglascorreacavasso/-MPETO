"""D24: estação desktop ligada ao serviço existente. Não cria nem inicia serviços."""
import argparse
import json
import sqlite3
from contextlib import ExitStack, closing
from pathlib import Path
from .core import Impeto
from .portfolio import Portfolio
from .events import EventSupervisor
from .service_panel import ServicePanel

def readonly(path):
    path=Path(path).resolve(strict=True)
    return sqlite3.connect(path.as_uri()+"?mode=ro",uri=True,timeout=2)

class _MissionReport(Impeto):
    def __init__(self,db):self.db=db

class _PortfolioReport(Portfolio):
    def __init__(self,db,impeto):self.db=db;self.impeto=impeto

class _EventReport(EventSupervisor):
    def __init__(self,port):self.port=port;self.db=port.db;self.last=None
    def report(self,rid):
        self.last=super().report(rid)
        return self.last

class MissionDesktop:
    def __init__(self,path,service_id):self.panel=ServicePanel(path,service_id)
    def snapshot(self):
        with ExitStack() as stack:
            service=stack.enter_context(closing(self.panel._db()))
            cfg=json.loads(self.panel._row(service)[0])
            p=stack.enter_context(closing(readonly(cfg["portfolio_db"])))
            i=stack.enter_context(closing(readonly(cfg["impeto_db"])))
            p.execute("BEGIN");i.execute("BEGIN")
            broker=_EventReport(_PortfolioReport(p,_MissionReport(i)))
            service_snapshot=self.panel.snapshot(broker)
            # Cada banco tem sua própria leitura consistente. Não é uma transação distribuída.
            return {"service":service_snapshot,"portfolio":broker.last["portfolio"],"events":broker.last["events"]}
    def stop(self,revision,*,approved=False):
        # A revisão apresentada, nunca uma revisão atualizada silenciosamente.
        return self.panel.control("stop",revision,approved=approved)

def build(root,model,*,confirm=None):
    from .desktop_ui import Desktop,ttk,tk
    from tkinter import messagebox
    app=Desktop(root,"ÍMPETO","Central de missão local — controle cooperativo","#43dce7")
    main=app.tab("Central de missão"); logic=app.tab("Mesa lógica"); proof=app.tab("Provas e controles")
    state={"snapshot":None}
    header=ttk.Frame(main);header.pack(fill="x")
    metrics=tk.StringVar(value="Sem leitura")
    ttk.Label(header,textvariable=metrics,wraplength=1000).pack(anchor="w",pady=(0,8))
    tree=app.table(main,[("mission","Missão",270),("state","Estado registrado",190),("proof","Tarefas concluídas",160),("pending","Bloqueio",280)],height=7)
    app.label(main,"Eventos, ativação e reserva (observação por banco)").pack(anchor="w")
    overview=app.text(main,height=7)
    app.label(logic,"Tarefas e estado do motor, incluindo tentativas e motivo").pack(anchor="w")
    tasks=app.table(logic,[("mission","Missão",160),("task","Tarefa",120),("state","Estado",135),("attempts","Tentativas",90),("reason","Motivo",340)])
    detail=app.text(logic,height=8)
    app.label(proof,"Recibos registrados e auditoria de controle; não é revalidação independente.").pack(anchor="w")
    evidence=app.text(proof,height=19)
    bar=ttk.Frame(main);bar.pack(fill="x")
    def controls():
        s=state["snapshot"]
        allow=bool(s and s["service"]["state"]=="running" and s["service"]["owned"] and not s["service"]["stop_requested"])
        pause.state(["!disabled"] if allow and not app.busy else ["disabled"])
    def clear(exc):
        state["snapshot"]=None;metrics.set("Dados indisponíveis")
        for t in (tree,tasks):app.rows(t,[])
        for box in (overview,detail,evidence):app.set_text(box,"")
        app.status.set("Consulta ou controle recusado; atualize para obter nova revisão. "+type(exc).__name__)
    def show(data):
        state["snapshot"]=data;s,p=data["service"],data["portfolio"];b=p["budget"]
        metrics.set(f"Serviço {s['state']}  |  Carteira {p['status']}  |  Polls {s['polls']}/{s['max_polls']}  |  Reservas {b['reserved_steps']}/{b['max_steps']}")
        app.rows(tree,[(m["mission_id"],m["report"]["status"],f"{sum(t['state']=='succeeded' for t in m['report']['tasks'])}/{len(m['report']['tasks'])}",m["deferred"] or "—") for m in p["missions"]])
        app.rows(tasks,[(m["mission_id"],t["id"],t["state"],t["attempts"],t["reason"] or "—") for m in p["missions"] for t in m["report"]["tasks"]])
        app.set_text(overview,{"rule":s["rule"],"enabled":s["portfolio_observation"]["enabled"],"stop_requested":s["stop_requested"],"reason":s["reason"],"events":data["events"],"inflight":b["inflight"],"activation":p.get("active_activation")})
        app.set_text(detail,{"supervision":p["supervision"],"allocations":b["allocations"]})
        app.set_text(evidence,{"recent_controls":s["recent_controls"],"receipts":[{"mission":m["mission_id"],"task":t["id"],"receipt":t["receipt"]} for m in p["missions"] for t in m["report"]["tasks"] if t["receipt"] is not None]})
        app.status.set("Observação local atualizada. Fechar a janela não encerra o serviço.")
    def refresh():app.submit(model.snapshot,show,clear,controls)
    def request_stop():
        snap=state["snapshot"]
        if not snap or app.busy:return
        rev=snap["service"]["revision"]
        ask=confirm or (lambda:messagebox.askyesno("Pausa cooperativa","Solicitar parada após o trabalho já admitido? A retomada continua no host autorizado.",parent=root))
        if ask() is not True:return
        def stopped(_):
            # Não mascarar parada solicitada como serviço parado.
            state["snapshot"]=None;metrics.set("Parada solicitada — atualize para confirmar o encerramento.")
            for t in (tree,tasks):app.rows(t,[])
            for box in (overview,detail,evidence):app.set_text(box,"")
            app.status.set("Ordem registrada. Não encerra o processo nem revoga a regra.")
        app.submit(lambda:model.stop(rev,approved=True),stopped,clear,controls)
    refresh_button=app.button(bar,"Atualizar",refresh);refresh_button.pack(side="left")
    pause=app.button(bar,"Solicitar pausa",request_stop);pause.pack(side="left",padx=8)
    app.label(bar,"Retomada e recuperação: host autorizado.").pack(side="left",padx=8)
    controls()
    app.refresh_button=refresh_button;app.pause_button=pause;app.mission_table=tree;app.task_table=tasks;app.evidence_widget=evidence;app.state=state
    return app

def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument("--db",required=True);parser.add_argument("--id",required=True)
    args=parser.parse_args()
    import tkinter as tk
    model=MissionDesktop(args.db,args.id);root=tk.Tk();app=build(root,model)
    root.after(0,app.refresh_button.invoke);root.mainloop()
if __name__=="__main__":main()
