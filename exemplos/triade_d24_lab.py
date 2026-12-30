"""D24: painéis consumidores dos motores reais; fixture local, perfil explícito."""
import argparse
import json
import os
import sys
import tempfile
import threading
import time
from pathlib import Path
from triade_d23_lab import Fixture,signal_policy,join,require,denied,peer_snapshot
from triade_d22_lab import PEERS,RAW
from impeto.desktop import MissionDesktop,build as build_impeto
from impeto.core import LeaseBusy
for project in ("EXEGESE","EXECUTOR-UNIVERSAL"):
    sys.path.insert(0,str(PEERS/project/"programa"))
from exegese.desktop import InterpretationDesktop,build as build_exegese
from executor_universal.desktop import ExecutionDesktop,build as build_executor

def exercise(f,with_ui=False):
    m=f.m
    x=InterpretationDesktop(f.p/"x.json");e=ExecutionDesktop(f.p/"e.json")
    # No UI access to the fixture's execution methods.
    catalog=e.catalog()
    require(set(catalog["catalog"])==set(m["allowed_capabilities"]),"catálogo divergente")
    proposal=x.objective()
    require(proposal["diagnosis"]["ready"] and proposal["commands"]==f.commands,"prévia divergente")
    require(x.history()=={"available":False,"commands":[]} and e.lookup(f.commands[0])["status"]=="not_found","prévia escreveu journal")
    before=(f.p/"e.db").read_bytes()
    views=None
    if with_ui:
        import tkinter as tk
        errors=[]
        root=tk.Tk();root.withdraw()
        def capture_callback(*a):errors.append(str(a[1]))
        root.report_callback_exception=capture_callback
        def create(builder,model,**kwargs):
            window=tk.Toplevel(root);window.report_callback_exception=capture_callback
            app=builder(window,model,**kwargs);window.update_idletasks();return app
        def pump(app,button,tab):
            app.tabs.select(tab);root.update()
            require(button.winfo_ismapped() and button.winfo_height()>4,"controle não visível")
            button.invoke()
            end=time.monotonic()+20
            while app.busy and time.monotonic()<end:
                root.update();time.sleep(.02)
            root.update()
            require(not app.busy and not errors,"falha gráfica "+str(errors))
        def close(app):
            app.close();root.update()
        views=(root,pump,create,close,errors)
        ax=create(build_exegese,x)
        ax.instruction.set("calcular sha256 de a.txt");ax.task.set("task-001")
        pump(ax,ax.check_button,0)
        require(ax.state["command"]==f.commands[0],"prévia gráfica divergente")
        ax.instruction.set("faça tudo");pump(ax,ax.check_button,0)
        require(ax.state["command"] is None and ax.copy_button.instate(["disabled"]),"contrato obsoleto copiável")
        pump(ax,ax.inspect_button,1)
        require(len(ax.catalog_table.get_children())==len(catalog["catalog"]),"catálogo EXEGESE gráfico")
        pump(ax,ax.history_button,2);require(len(ax.history_table.get_children())==0,"histórico inventado")
        close(ax)
        ae=create(build_executor,e)
        pump(ae,ae.inspect_button,0);require(len(ae.catalog_table.get_children())==len(catalog["catalog"]),"catálogo Executor gráfico")
        ae.command.insert("1.0",json.dumps(f.commands[0]));root.update()
        pump(ae,ae.lookup_button,1);require(ae.state["result"]["status"]=="not_found","lookup prévio gráfico")
        close(ae)
    require((f.p/"e.db").read_bytes()==before and not (f.p/"x.db").exists(),"prévias/consulta escreveram")
    b=f.b;b.arm("r","p",signal_policy(f.size),approved=True);f.signal("r","ready")
    s=f.service("r",interval_ms=20);i=MissionDesktop(f.p/"service.db","s")
    reached=threading.Event();release=threading.Event()
    def after(cmd,_):
        if cmd["task_id"]=="task-001":
            reached.set();require(release.wait(45),"gui não liberou tarefa")
    s.start(f.factory(after),approved=True)
    try:
        require(reached.wait(30),"primeiro recibo não gravado")
        r=i.snapshot()
        require(r["service"]["state"]=="running" and r["portfolio"]["budget"]["inflight"] is not None,"observação de reserva ativa")
        denied(lambda:i.stop(r["service"]["revision"]))
        denied(lambda:i.stop("stale",approved=True),LeaseBusy)
        if with_ui:
            confirm=[False]
            ai=create(build_impeto,i,confirm=lambda:confirm[0])
            pump(ai,ai.refresh_button,0)
            require(len(ai.mission_table.get_children())==1 and len(ai.task_table.get_children())==f.size,"fila real não renderizada")
            pump(ai,ai.pause_button,0)
            require(not i.snapshot()["service"]["stop_requested"],"pausa sem aprovação")
            confirm[0]=True;pump(ai,ai.pause_button,0)
            require(i.panel.snapshot()["stop_requested"],"pausa gráfica não registrada")
            close(ai)
        else:require(i.stop(r["service"]["revision"],approved=True)["stop_requested"],"parada não registrada")
    finally:release.set()
    join(s,"stopped")
    require(f.check(1)["receipts"]==1,"pausa executou tarefa extra")
    paused=i.snapshot();require(paused["service"]["polls"]==1,"poll extra")
    s.start(f.factory(),approved=True,resume=True);join(s,"finished")
    final=f.check(f.size)
    done=i.snapshot();require(done["portfolio"]["status"]=="completed","painel não mostra conclusão")
    before=peer_snapshot(f.p);saved=[]
    for cmd in f.commands:
        rr=e.lookup(cmd);require(rr["verified"],"lookup não verificado");saved.append(rr)
    require(len(x.history()["commands"])==f.size,"histórico de interpretação incompleto")
    if with_ui:
        ax=create(build_exegese,x);pump(ax,ax.history_button,2)
        require(len(ax.history_table.get_children())==f.size,"histórico gráfico incompleto");close(ax)
        ae=create(build_executor,e);ae.command.insert("1.0",json.dumps(f.commands[0]));root.update()
        pump(ae,ae.lookup_button,1);require(ae.state["result"]["verified"],"recibo gráfico inválido")
        ae.command.delete("1.0","end");ae.command.insert("1.0","{}");root.update()
        pump(ae,ae.lookup_button,1);require(ae.state["result"] is None,"recibo antigo após erro")
        close(ae)
        ai=create(build_impeto,i);pump(ai,ai.refresh_button,0)
        require(ai.pause_button.instate(["disabled"]) and ai.state["snapshot"]["portfolio"]["status"]=="completed","controle incorreto após conclusão")
        ai.tabs.select(1);root.update();require(ai.task_table.winfo_ismapped(),"mesa lógica não visível")
        ai.tabs.select(2);root.update();require(ai.evidence_widget.winfo_ismapped() and "receipt" in ai.evidence_widget.get("1.0","end"),"provas não exibidas")
        require(not errors,"erro em navegação gráfica")
        close(ai);root.destroy()
    require(peer_snapshot(f.p)==before and (f.root/"a.txt").read_bytes()==RAW,"consultas alteraram provas ou alvo")
    return {"platform":os.name,"adapter":catalog["adapter"],"executed":True,"gui_widgets_exercised":with_ui,"homologated":False,
            "criteria":f.size,"receipts":final["receipts"],"interpretations":final["interpretations"],"reserved_steps":final["reserved_steps"],
            "paused_after":1,"resumed_to_completion":True,"preview_no_persistence":True,"lookup_no_reexecution":True,
            "stale_control_refused":True,"files_unchanged":True,"screens":9 if with_ui else 0,"gui_no_callback_errors":with_ui}

def main():
    p=argparse.ArgumentParser();p.add_argument("--allow-lab",action="store_true")
    p.add_argument("--profile",choices=("posix","windows"),required=True);p.add_argument("--ui",action="store_true")
    args=p.parse_args()
    if not args.allow_lab:raise PermissionError("autorize apenas fixture de laboratório")
    with tempfile.TemporaryDirectory(prefix="triade-d24-") as path:
        f=Fixture(Path(path)/"desktop",args.profile,"desktop",3)
        try:print(json.dumps(exercise(f,args.ui),sort_keys=True))
        finally:f.close()
if __name__=="__main__":main()
