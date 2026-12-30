"""Demo de laboratório em diretório temporário; nunca usa arquivos pessoais."""
import hashlib
import json
from pathlib import Path
import sqlite3
import tempfile
from impeto.core import Impeto
from impeto.experience import ExperienceBook
from impeto.ipc import LocalWorker
from impeto.protocolo import canonical

HERE=Path(__file__).resolve().parents[1]
PEERS=HERE.parent

def demo():
    with tempfile.TemporaryDirectory(prefix="triade-d4-") as tmp:
        p=Path(tmp); root=p/"alvos";root.mkdir()
        for name,content in (("a.txt",b"wrong"),("b.txt",b"target"),("c.txt",b"other")):
            (root/name).write_bytes(content)
        template=json.loads((HERE/"exemplos/mission.json").read_text())
        template["allowed_capabilities"]=["files.list","files.sha256"]
        template["criteria"]=[{"predicate_id":"files.locate_sha256","arguments":{
            "sha256":hashlib.sha256(b"target").hexdigest(),"max_candidates":3}}]
        template["budget"]["max_tasks"]=4
        i=Impeto(p/"impeto.db");book=ExperienceBook(p/"experiencia.db")
        try:
            for index in (1,2):
                mission=json.loads(canonical(template));mission["mission_id"]=f"demo-d4-{index}"
                econf=p/f"executor-{index}.json";xconf=p/f"exegese-{index}.json"
                edb=p/f"executor-{index}.db";xdb=p/f"exegese-{index}.db"
                econf.write_text(canonical({"mission":mission,"db":str(edb),"root":str(root)}),encoding="utf-8")
                executor=LocalWorker("executor",PEERS/"EXECUTOR-UNIVERSAL/programa",econf,mission)
                xconf.write_text(canonical({"mission":mission,"db":str(xdb),"catalog":executor.catalog()}),encoding="utf-8")
                exegese=LocalWorker("exegese",PEERS/"EXEGESE/programa",xconf,mission)
                report=book.run(i,mission,exegese.translate,executor.execute,lookup=executor.lookup)
                with sqlite3.connect(edb) as db:
                    receipts=db.execute("SELECT count(*) FROM receipts").fetchone()[0]
                print(json.dumps({"mission":index,"status":report["status"],"found":report["discovery"]["found_path"],
                                  "receipts":receipts,**report["experience"]},ensure_ascii=False))
        finally:
            book.close();i.close()

if __name__=="__main__":demo()
