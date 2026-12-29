"""BIM Gerente candidato + ÍMPETO/EXEGESE/Executor reais. Apenas fixtures."""
import argparse
import hashlib
import importlib
import json
import sys
import tempfile
import threading
import time
import types
from pathlib import Path
from unittest.mock import patch
from triade_d23_lab import Fixture,join,require,denied,peer_snapshot,rows,ServicePanel,revoke_during_tick
from impeto.gerente import GerenteHost,SOURCE,EVENT_TYPE

HOST_BLOBS={"bim_gerente.py":"e985a54a3712daeb6c37c1d0071cd1f7d9a98d18",
            "bim_acoes.py":"cecfa2acc0f62933a3534114fde6ef502822f0fc",
            "bim_maestro.py":"ebe6a5cd8ef33f99598ca242e2cf64c2c54ee08d"}
def blob(raw):
    return hashlib.sha1(b"blob "+str(len(raw)).encode()+b"\0"+raw).hexdigest()

def run(profile,source,repeat):
    with tempfile.TemporaryDirectory(prefix="triade-d26-") as t:
        p=Path(t);host=p/"host";host.mkdir()
        for n,h in HOST_BLOBS.items():
            raw=(source/n).read_bytes()
            require(blob(raw)==h,"fonte BIM divergente: "+n)
            (host/n).write_bytes(raw)
        # Classificador, tratamento, ficha e fala reais. Apenas dependências
        # externas de Ollama e agenda isoladas; sem projetos/filas do usuário.
        guard=types.ModuleType("ollama_guard");guard.generation_slot=lambda:require(False,"Ollama não permitido")
        guard.OllamaBusy=type("OllamaBusy",(Exception,),{})
        providers=types.ModuleType("bim_provedores");providers.OLLAMA="http://127.0.0.1:1"
        stubs={"ollama_guard":guard,"bim_provedores":providers,"bim_agenda":None}
        with patch.dict(sys.modules,stubs),patch.object(sys,"path",[str(host),*sys.path]):
            g=importlib.import_module("bim_gerente")
            a=importlib.import_module("bim_acoes")
            g.bim_maestro.modelo_disponivel=lambda:None
            g.pasta_do_programa=lambda *_a,**_kw:None
            # Nenhum retorno à fila legada, nem escrita/arranque de outro executor.
            def forbidden(*_a,**_kw):raise AssertionError("fila legada invocada")
            g.escrever_pedido=forbidden;g.garantir_consumo_fila=forbidden
            d=g.montar_pedido("Conferir a fixture a.txt por hash e tamanho. Pronto quando os três critérios forem verificados.",origem="bancada D26")
            require(d["sem_modelo"] and a.classificar_resposta("sim")=="sim" and a.classificar_resposta("não")=="nao","classificador/ficha real divergente")
            f=Fixture(p/"lab",profile,"bim",3)
            try:
                f.b.arm("gerente","p",{"mode":"signal","source":SOURCE,"event_type":EVENT_TYPE,"max_events":1,
                            "tick_limit":3,"quantum":1,"chunk_ticks":1},approved=True)
                s=f.service("gerente")
                h=GerenteHost(s,f.factory(),d,f.m,approved=True)
                require(not g.tratar("impeto iniciar").get("feito"),"rota ativou sem configuração")
                denied(lambda:g.configurar_impeto(h))
                g.configurar_impeto(h,aprovado=True)
                require(g.tratar("impeto status")["feito"]["estado"]["event"]["status"]=="not_admitted","status inicial")
                require(not g.tratar("impeto iniciar outra missao").get("feito"),"texto escolheu missão")
                plan=g.tratar("impeto iniciar")["feito"]
                require(plan["revisao"]==h.review(),"revisão apresentada diverge")
                g.tratar("sim");g.tratar("confirmo impeto?")
                require(g.aguardando() and h.status()["event"]["status"]=="not_admitted","sim genérico/duvidoso admitido")
                g.tratar("confirmo impeto")
                require(g.aguardando() and h.status()["event"]["status"]=="not_admitted","eco imediato admitido")
                require(g.tratar("não")["feito"]["cancelado"],"cancelamento não consumiu")
                require(h.status()["event"]["status"]=="not_admitted","cancelamento admitiu")
                # Novo vínculo revoga a confirmação pendente, sem tocar a regra.
                g.tratar("impeto iniciar");g.configurar_impeto(h,aprovado=True)
                g.tratar("confirmo impeto")
                require(not g.aguardando() and h.status()["event"]["status"]=="not_admitted","reconfiguração preservou confirmação")
                # TTL real avaliado sem esperar 180s: encurtar constante local do teste.
                original=g._TTL;g._TTL=0.02;g.tratar("impeto iniciar");time.sleep(.04)
                g.tratar("confirmo impeto");g._TTL=original
                require(not g.aguardando() and h.status()["event"]["status"]=="not_admitted","expiração admitiu")
                # Confirmação real, dois solicitantes simultâneos, pausa após recibo.
                reached=threading.Event();release=threading.Event()
                def after(c,_):
                    if c["task_id"]=="task-001":
                        reached.set();require(release.wait(30),"pausa não liberada")
                h=GerenteHost(s,f.factory(after),d,f.m,approved=True);g.configurar_impeto(h,aprovado=True)
                plan=g.tratar("impeto iniciar")["feito"];time.sleep(2.05)
                results=[];workers=[threading.Thread(target=lambda:results.append(g.tratar("confirmo impeto"))) for _ in range(2)]
                for w in workers:w.start()
                for w in workers:w.join(20)
                try:
                    require(len(results)==2 and sum(bool((r.get("feito") or {}).get("estado",{}).get("admission",{}).get("accepted")) for r in results)==1,"confirmação não foi singular")
                    require(reached.wait(30),"primeiro recibo ausente")
                    panel=ServicePanel(f.p/"service.db","s");snap=panel.snapshot()
                    panel.control("stop",snap["revision"],approved=True)
                finally:release.set()
                join(s,"stopped");f.check(1);before=peer_snapshot(f.p)
                require(g.tratar("impeto iniciar")["feito"]["estado"]["service"]["state"]=="stopped","BIM retomou sem recuperação")
                old=h.status()["event"]["event"]["activation_id"]
                from impeto.local_service import LocalEventService
                s2=LocalEventService(f.p/"service.db","s")
                s2.start(f.factory(),approved=True,resume=True);join(s2,"finished")
                result=f.check(3)
                final=g.tratar("impeto status")["feito"]["estado"]
                require(final["event"]["status"]=="completed" and final["event"]["event"]["activation_id"]==old,"estado final divergente")
                require(rows(f.p/"port.db","SELECT count(*) FROM activations")==[(1,)],"ativação repetida")
                after_state=peer_snapshot(f.p)
                require(all(row in after_state[k] for k in before for row in before[k]),"histórico regravado")
                g.tratar("confirmo impeto");require(f.check(3)["receipts"]==3,"repetição criou recibo")
                f.b.revoke("gerente",approved=True)
                require(g.tratar("impeto status")["feito"]["estado"]["event"]["enabled"] is False,"revogação não observada")
                g.configurar_impeto(None,aprovado=True)
                # Fluxo legado: recusa continua consumindo a confirmação sem escrever.
                g._planejar("pedido_na_fila","legado",{"pedidos":[d]},"Posso?")
                require(g.tratar("não")["feito"]["cancelado"],"recusa legada quebrada")
            finally:release.set() if 'release' in locals() else None;f.close()
        runs=[]
        for i in range(repeat):
            fixture=Fixture(p/("revoke-"+str(i)),profile,"revoga"+str(i),3)
            try:runs.append(revoke_during_tick(fixture))
            except Exception:
                report=fixture.i.report(fixture.key)
                print(json.dumps({"revoke_round":i+1,"mission_status":report["status"],
                                  "task_states":[t["state"] for t in report["tasks"]],
                                  "attempts":[t["attempts"] for t in report["tasks"]],
                                  "trace":fixture.trace},ensure_ascii=False),file=sys.stderr)
                raise
            finally:fixture.close()
        return {**result,"executed":True,"platform":profile,"host_blobs":HOST_BLOBS,"native_adapter":f.adapter,
                "real_gerente_confirmation":True,"real_acoes_classifier":True,"voice_not_exercised":True,
                "explicit_config":True,"generic_echo_ambiguous_expired_cancel_denied":True,"concurrent_confirmation_once":True,
                "explicit_resume":True,"revoked_observed":True,"legacy_queue_not_invoked":True,
                "d23_revoke_runs":len(runs),"d23_revoke_receipts_each":[x["receipts"] for x in runs],
                "homologated":False}

if __name__=="__main__":
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--allow-lab",action="store_true");cli.add_argument("--profile",choices=["windows","posix"],required=True)
    cli.add_argument("--host-dir",type=Path,required=True);cli.add_argument("--repeat-revoke",type=int,default=3)
    a=cli.parse_args()
    if not a.allow_lab or not 1<=a.repeat_revoke<=10:cli.error("bancada explícita e repetição 1–10 exigidas")
    print(json.dumps(run(a.profile,a.host_dir,a.repeat_revoke),ensure_ascii=False,indent=2))
