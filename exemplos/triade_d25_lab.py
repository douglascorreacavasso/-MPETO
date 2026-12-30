"""Bancada D25: Gerente real fixado pelo blob; dependências externas isoladas."""
import argparse
import hashlib
import importlib.util
import json
import os
import sys
import tempfile
import threading
import types
import unicodedata
from pathlib import Path
from unittest.mock import patch
from triade_d23_lab import Fixture,join,denied,require,peer_snapshot,rows,ServicePanel
from impeto.gerente import GerenteHandoff,SOURCE,EVENT_TYPE

HOST_COMMIT="4f1a9ecf01880a7489296923299df8bf523bdda8"
HOST_BLOB="3ae2cbade7b3e74c9d047f85ba5614b1576fb03f"

def load_pedido(source,root):
    raw=source.read_bytes()
    require(hashlib.sha1(b"blob "+str(len(raw)).encode()+b"\0"+raw).hexdigest()==HOST_BLOB,"fonte BIM não corresponde ao commit revisado")
    maestro=types.ModuleType("bim_maestro");maestro.modelo_disponivel=lambda:None
    acoes=types.ModuleType("bim_acoes")
    acoes._norm=lambda t:"".join(c for c in unicodedata.normalize("NFKD",str(t).lower()) if not unicodedata.combining(c))
    target=root/"bim_gerente.py";target.write_bytes(raw)
    spec=importlib.util.spec_from_file_location("bim_gerente_lab",target)
    module=importlib.util.module_from_spec(spec)
    # Isolar import, sem Ollama nem fila de desenvolvimento.
    with patch.dict(sys.modules,{"bim_maestro":maestro,"bim_acoes":acoes}),patch.object(sys,"path",sys.path.copy()):
        spec.loader.exec_module(module)
        # Não procurar projetos reais.
        module.pasta_do_programa=lambda *_a,**_kw:None
        pedido=module.montar_pedido("Conferir a fixture a.txt por hash e tamanho. Pronto quando os três critérios forem verificados.",origem="bancada D25")
        md=module.texto_do_pedido_md(pedido)
        require("## Pronto quando" in md and "## Teste" in md and pedido["sem_modelo"],"ficha real divergente")
    require(target.read_bytes()==raw,"fonte BIM alterada")
    return pedido

def run(profile,source):
    with tempfile.TemporaryDirectory(prefix="triade-d25-") as t:
        p=Path(t);d=load_pedido(source,p);f=Fixture(p/"lab",profile,"gerente",3)
        try:
            f.b.arm("gerente","p",{"mode":"signal","source":SOURCE,"event_type":EVENT_TYPE,
                    "max_events":1,"tick_limit":3,"quantum":1,"chunk_ticks":1},approved=True)
            h=GerenteHandoff(f.b,"gerente");proof=h.review(d,f.m);rev=proof["revision"]
            require(h.observe(d,f.m,rev)["status"]=="not_admitted","admissão antecipada")
            denied(lambda:h.submit(d,f.m,rev))
            denied(lambda:h.submit({**d,"titulo":"Alterado"},f.m,rev,approved=True))
            require(h.submit(d,f.m,rev,approved=True)["accepted"],"pedido não admitido")
            require(not h.submit(d,f.m,rev,approved=True)["accepted"],"duplicação")
            s=f.service("gerente")
            reached=threading.Event();release=threading.Event()
            def after(c,_):
                if c["task_id"]=="task-001":
                    reached.set();require(release.wait(30),"pausa não liberada")
            s.start(f.factory(after),approved=True)
            try:
                require(reached.wait(30),"primeiro recibo ausente")
                panel=ServicePanel(f.p/"service.db","s");snap=panel.snapshot()
                panel.control("stop",snap["revision"],approved=True)
            finally:release.set()
            join(s,"stopped");f.check(1)
            old=h.observe(d,f.m,rev);snapshot=peer_snapshot(f.p)
            require(old["event"]["state"]=="running","evento não preservado")
            f.close();f.open()
            h=GerenteHandoff(f.b,"gerente")
            require(not h.submit(d,f.m,rev,approved=True)["accepted"],"duplicado após reinício")
            from impeto.local_service import LocalEventService
            s2=LocalEventService(f.p/"service.db","s")
            s2.start(f.factory(),approved=True,resume=True);join(s2,"finished")
            result=f.check(3);final=h.observe(d,f.m,rev)
            require(final["event"]["state"]=="closed" and final["status"]=="completed" and final["event"]["activation_id"]==old["event"]["activation_id"],"retomada divergente")
            after=peer_snapshot(f.p)
            require(all(row in after[k] for k in snapshot for row in snapshot[k]),"histórico regravado")
            require(rows(f.p/"port.db","SELECT count(*) FROM activations")==[(1,)],"ativação duplicada")
            f.b.revoke("gerente",approved=True)
            denied(lambda:h.submit(d,f.m,rev,approved=True))
            return {**result,"executed":True,"platform":profile,"adapter":f.adapter,"host_commit":HOST_COMMIT,
                    "host_blob":HOST_BLOB,"host_ficha_real":True,"host_dependencies_stubbed":True,
                    "explicit_approval":True,"stale_denied":True,"duplicate_denied":True,"revoked_denied":True,
                    "paused_after_one":True,"same_activation":True,"live_bim":False,"homologated":False}
        finally:f.close()

if __name__=="__main__":
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--allow-lab",action="store_true");cli.add_argument("--profile",choices=["windows","posix"],required=True)
    cli.add_argument("--host-source",type=Path,required=True)
    args=cli.parse_args()
    if not args.allow_lab:cli.error("--allow-lab é obrigatório")
    print(json.dumps(run(args.profile,args.host_source),ensure_ascii=False,indent=2))
