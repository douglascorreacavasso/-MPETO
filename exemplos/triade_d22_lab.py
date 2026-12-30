"""D22: bancada de integração opt-in, fixtures próprias e subprocessos reais.

A falha é injetada na fronteira de retorno do Executor: seu recibo já foi
persistido, então o coordenador termina com os._exit. O lease expira pelo
relógio real. Não editar bancos, relógio, recibos ou políticas para recuperar.
"""
import argparse
import hashlib
import json
import os
import sqlite3
import subprocess
import sys
import tempfile
import time
from contextlib import ExitStack, closing
from pathlib import Path

BASE = Path(__file__).resolve().parents[1]
PEERS = BASE.parent
sys.path.insert(0, str(BASE / "programa"))
from impeto.core import Impeto, LeaseBusy, plan
from impeto.ipc import LocalWorker
from impeto.portfolio import Portfolio, key_for
from impeto.proof import verified_observation
from impeto.protocolo import canonical

RAW = b"alpha beta\nalpha\n"
CAPS = {"files.sha256", "files.stat", "files.text_count", "files.line_count",
        "files.word_count", "files.text_stats"}
TASKS = [f"task-{i:03d}" for i in range(1, 9)]
CRASH_TASK = TASKS[2]
BUDGET = 10
EXIT_CRASH = 73
PHASES = ("prepare", "start", "crash", "inspect", "recover-outage", "finish")


def mission():
    m = json.loads((BASE / "exemplos/mission.json").read_text(encoding="utf-8"))
    m["mission_id"] = "mission-d22-lab"
    m["objective"] = "Conferir oito critérios estáticos sobre a fixture autorizada, sem alterar arquivos."
    p = {"path": "a.txt"}
    m["criteria"] = [
        {"predicate_id": pred, "arguments": args} for pred, args in (
            ("files.sha256.verified", p),
            ("files.sha256.equals", {**p, "sha256": hashlib.sha256(RAW).hexdigest()}),
            ("files.stat.size_is", {**p, "bytes": len(RAW)}),
            ("files.stat.size_at_most", {**p, "max_bytes": len(RAW)}),
            ("files.text_count.at_least", {**p, "needle": "alpha", "min_count": 2}),
            ("files.line_count.at_least", {**p, "min_lines": 2}),
            ("files.word_count.at_least", {**p, "min_words": 3}),
            ("files.text_stats.at_least", {**p, "min_lines": 2, "min_words": 3}))]
    m["allowed_capabilities"] = sorted(CAPS)
    m["budget"].update(max_tasks=8, max_attempts_per_task=1, max_duration_seconds=300)
    return m


def select_profile(profile):
    # Sem fallback: escolha local explícita, não inferida do envelope.
    if profile == "windows" and os.name == "nt":
        return "windows-readonly-d21-candidate"
    if profile == "posix" and os.name == "posix":
        return "posix-readonly-d8"
    raise RuntimeError("plataforma nativa explicitamente selecionada e necessária")


def require(condition, message):
    if not condition:
        raise AssertionError(message)


def denied(fn, error=PermissionError):
    try:
        fn()
    except error:
        return
    raise AssertionError("gate de autorização/lease não recusou")


def write_json(path, value):
    path.write_text(canonical(value), encoding="utf-8")


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8"))


def rows(path, statement, params=()):
    # Context manager do sqlite3 não fecha a conexão! Closing necessário no Windows.
    with closing(sqlite3.connect(path)) as conn:
        return conn.execute(statement, params).fetchall()


def peer_snapshot(p):
    return {
        "receipts": rows(p / "e.db", "SELECT * FROM receipts ORDER BY id"),
        "interpretations": rows(p / "x.db", "SELECT * FROM interpretations ORDER BY id"),
    }


def states(report, expected, attempts):
    require([t["state"] for t in report["tasks"]] == expected, "estados inesperados")
    require([t["attempts"] for t in report["tasks"]] == attempts, "tentativas inesperadas")


def phase(p, profile, name):
    adapter = select_profile(profile)
    m = mission()
    key = key_for(m)
    ec, xc = p / "e.json", p / "x.json"
    if name == "prepare":
        root = p / "root"
        root.mkdir()
        root = root.resolve(strict=True)
        (root / "a.txt").write_bytes(RAW)
        (root / "b.txt").write_bytes(b"outside grant")
        cfg = {"mission": m, "db": str(p / "e.db"), "root": str(root)}
        if profile == "windows":
            # Apenas para a raiz temporária criada e concedida por esta bancada.
            sys.path.insert(0, str(PEERS / "EXECUTOR-UNIVERSAL/programa"))
            from executor_universal.windows_native import NativeWindows
            native = NativeWindows()
            h, info = native.open_root(str(root))
            try:
                cfg["windows_candidate"] = {"approved": True, "root_identity": list(info.identity)}
            finally:
                native.close(h)
        else:
            cfg["strict_static"] = True
        write_json(ec, cfg)
        e = LocalWorker("executor", PEERS / "EXECUTOR-UNIVERSAL/programa", ec, m)
        require(set(e.catalog()) == CAPS, "catálogo fora do recorte")
        write_json(xc, {"mission": m, "db": str(p / "x.db"), "catalog": e.catalog()})
    e = LocalWorker("executor", PEERS / "EXECUTOR-UNIVERSAL/programa", ec, m)
    x = LocalWorker("exegese", PEERS / "EXEGESE/programa", xc, m)
    trace = {"translate": [], "execute": [], "lookup": []}

    def translate(mission_, tid, *args):
        trace["translate"].append(tid)
        require(not (name in ("recover-outage", "finish") and tid == CRASH_TASK),
                "reinterpretação de comando durável")
        return x.translate(mission_, tid, *args)

    def execute(cmd):
        tid = cmd["task_id"]
        trace["execute"].append(tid)
        require(not (name in ("recover-outage", "finish") and tid == CRASH_TASK),
                "reexecução da tarefa interrompida")
        result = e.execute(cmd)
        if name == "crash":
            require(tid == CRASH_TASK, "tarefa de interrupção inesperada")
            r, evidence = result
            require(r["adapter_id"] == adapter and verified_observation(cmd, r, evidence),
                    "recibo ainda não comprovado")
            # O processo worker já terminou. O coordenador não passa pelo finally.
            os._exit(EXIT_CRASH)
        return result

    def lookup(cmd):
        tid = cmd["task_id"]
        trace["lookup"].append(tid)
        if name == "recover-outage":
            require(tid == CRASH_TASK, "consulta inesperada")
            # Injeção deliberada: a ausência de resposta não é prova de ausência.
            raise ConnectionError("indisponibilidade de lookup injetada na bancada")
        return e.lookup(cmd)

    def services(mission_):
        require(mission_ == m, "missão alterada")
        return translate, execute, lookup

    with ExitStack() as st:
        i = Impeto(p / "i.db"); st.callback(i.close)
        port = Portfolio(p / "p.db", i); st.callback(port.close)
        def activation(*, resume=False, chunk=1, approved=True):
            return port.activate("lab", "activation-d22", services, approved=approved,
                                 resume=resume, tick_limit=BUDGET, chunk_ticks=chunk)
        if name == "prepare":
            require(x.diagnose_objective(m)["ready"], "diagnóstico não pronto")
            require(len(x.preview_objective(m)) == 8, "prévia automática incompleta")
            steps = [{"task_id": t["id"], "instruction": t["instruction"],
                      "depends_on": [] if n == 0 else [TASKS[n - 1]]}
                     for n, t in enumerate(plan(m))]
            commands = x.preview_dag(m, steps)
            require(len(commands) == 8, "DAG incompleto")
            denied(lambda: i.register_proposal(m, commands))
            require(i.register_proposal(m, commands, approved=True) == key, "chave divergente")
            denied(lambda: port.register("lab", [m]))
            port.register("lab", [m], approved=True, policy={"max_steps": BUDGET, "weights": [1]})
            denied(lambda: activation(approved=False))
            require(not (p / "x.db").exists(), "prévia gravou tradução")
            require(rows(p / "e.db", "SELECT count(*) FROM receipts") == [(0,)], "prévia executou")
            write_json(p / "commands.json", commands)
            states(i.report(key), ["pending"] * 8, [0] * 8)
            return {"phase": name, "preview": 8, "capabilities": len(CAPS), "receipts": 0}
        if name == "start":
            result = activation(chunk=2)
            states(i.report(key), ["succeeded"] * 2 + ["pending"] * 6, [1, 1] + [0] * 6)
            require(result["status"] == "paused" and result["activation"]["consumed_ticks"] == 2,
                    "pausa de quantum inesperada")
            require(trace["execute"] == TASKS[:2] and trace["lookup"] == [], "despachos iniciais divergentes")
            return {"phase": name, "ticks": 2, "trace": trace}
        if name == "crash":
            denied(lambda: activation())
            activation(resume=True)
            raise AssertionError("interrupção esperada não ocorreu")
        if name == "inspect":
            report = port.report("lab")
            states(i.report(key), ["succeeded"] * 2 + ["dispatching"] + ["pending"] * 5,
                   [1, 1, 1] + [0] * 5)
            pending = report["budget"]["inflight"]
            require(pending is not None and report["budget"]["reserved_steps"] == 3, "reserva não preservada")
            require(len(peer_snapshot(p)["receipts"]) == 3, "recibo perdido não persistido")
            denied(lambda: port.recover_budget("lab", pending["id"], confirmed_stopped=False))
            denied(lambda: activation(resume=True), LeaseBusy)
            owner, expires = i.db.execute("SELECT owner,expires FROM controls WHERE mission=?", (key,)).fetchone()
            require(owner and expires > time.time(), "lease ativa ausente")
            denied(lambda: port.recover_budget("lab", pending["id"], confirmed_stopped=True), LeaseBusy)
            return {"phase": name, "inflight": pending["id"], "expires": expires,
                    "reserved_steps": 3, "dispatching": CRASH_TASK, "lease_gate": True}
        if name == "recover-outage":
            pending = port.report("lab")["budget"]["inflight"]
            require(pending is not None, "reserva perdida antes de reconciliar")
            # Somente o pai que coletou o exit code 73 aciona esta fase.
            port.recover_budget("lab", pending["id"], confirmed_stopped=True)
            require(port.report("lab")["budget"]["reserved_steps"] == 3, "reembolso indevido")
            result = activation(resume=True)
            states(i.report(key), ["succeeded"] * 2 + ["dispatching"] + ["pending"] * 5,
                   [1, 1, 1] + [0] * 5)
            require(result["status"] == "paused" and result["budget"]["reserved_steps"] == 4,
                    "reserva de lookup indisponível não preservada")
            require(trace == {"translate": [], "execute": [], "lookup": [CRASH_TASK]}, "lookup não isolado")
            return {"phase": name, "ticks": 4, "trace": trace}
        if name == "finish":
            result = activation(resume=True, chunk=6)
            report = i.report(key)
            states(report, ["succeeded"] * 8, [1] * 8)
            require(result["status"] == "completed" and result["activation"]["state"] == "closed"
                    and result["activation"]["consumed_ticks"] == BUDGET
                    and result["budget"]["reserved_steps"] == BUDGET
                    and result["budget"]["inflight"] is None, "carteira não concluída")
            require(trace == {"translate": TASKS[3:], "execute": TASKS[3:], "lookup": [CRASH_TASK]},
                    "retomada não foi exclusivamente lookup + tarefas restantes")
            snapshot = {k: v.copy() for k, v in trace.items()}
            replay = activation(resume=True)
            require(replay["activation"] == result["activation"] and trace == snapshot, "ativação terminal repetiu trabalho")
            commands = read_json(p / "commands.json")
            for cmd, task in zip(commands, report["tasks"]):
                r, ev = e.lookup(cmd)
                require(task["receipt"] == r and r["adapter_id"] == adapter
                        and verified_observation(cmd, r, ev), "prova final divergente")
            return {"phase": name, "ticks": BUDGET, "trace": trace, "verified": 8}
    raise ValueError("fase inválida")


def launch(p, profile, name, *, expected=0):
    proc = subprocess.run([sys.executable, str(Path(__file__).resolve()), "--allow-lab",
                           "--profile", profile, "--phase", name, "--fixture", str(p)],
                          capture_output=True, timeout=90)
    require(proc.returncode == expected, f"fase {name}: exit={proc.returncode}: "
            + proc.stderr.decode("utf-8", errors="replace")[-3000:])
    if expected != 0:
        return None
    return json.loads(proc.stdout)


def run_lab(profile, *, approved=False):
    if approved is not True:
        raise PermissionError("use --allow-lab")
    adapter = select_profile(profile)
    with tempfile.TemporaryDirectory(prefix="triade-d22-") as tmp:
        p = Path(tmp).resolve(strict=True)
        write_json(p / "lab.json", {"profile": profile, "lab": "triade-d22"})
        timeline = [launch(p, profile, "prepare"), launch(p, profile, "start")]
        initial = peer_snapshot(p)
        launch(p, profile, "crash", expected=EXIT_CRASH)
        before = peer_snapshot(p)
        require(len(before["receipts"]) == len(before["interpretations"]) == 3, "commit interrompido ausente")
        require(all(row in before[k] for k in initial for row in initial[k]), "histórico inicial alterado")
        check = launch(p, profile, "inspect")
        timeline.append({**check, "exit_code": EXIT_CRASH})
        # Espera real: nenhum patch de relógio, lease ou registro SQLite.
        delay = check["expires"] - time.time()
        require(0 < delay <= 61, "espera de lease inesperada")
        time.sleep(delay + 0.25)
        timeline.append(launch(p, profile, "recover-outage"))
        require(peer_snapshot(p) == before, "lookup indisponível alterou histórico")
        timeline.append(launch(p, profile, "finish"))
        after = peer_snapshot(p)
        require(all(row in after[k] for k in before for row in before[k]), "recibos ou traduções regravados")
        require(len(after["receipts"]) == len(after["interpretations"]) == 8, "contagens finais divergentes")
        require(rows(p / "i.db", "SELECT count(*) FROM journal") == [(8,)], "journal divergente")
        reservations = rows(p / "p.db", "SELECT state,count(*) FROM reservations GROUP BY state")
        require(dict(reservations) == {"abandoned": 1, "deferred": 1, "settled": 8}, "reservas divergentes")
        require((p / "root/a.txt").read_bytes() == RAW and (p / "root/b.txt").read_bytes() == b"outside grant",
                "fixture alterada")
        return {"executed": True, "platform": os.name, "adapter": adapter, "criteria": 8,
                "capabilities": 6, "receipts": 8, "interpretations": 8, "journal": 8,
                "ticks": BUDGET, "reservations": dict(reservations), "process_crash_exit": EXIT_CRASH,
                "recovered_by_lookup": True, "no_reexecution": True, "files_unchanged": True,
                "homologated": False, "timeline": timeline}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--allow-lab", action="store_true")
    ap.add_argument("--profile", required=True, choices=("windows", "posix"))
    ap.add_argument("--phase", choices=PHASES, help=argparse.SUPPRESS)
    ap.add_argument("--fixture", type=Path, help=argparse.SUPPRESS)
    a = ap.parse_args()
    if not a.allow_lab:
        print(json.dumps({"executed": False, "reason": "use --allow-lab", "homologated": False}))
        return 2
    try:
        select_profile(a.profile)
        if a.phase:
            require(a.fixture is not None and read_json(a.fixture / "lab.json") ==
                    {"profile": a.profile, "lab": "triade-d22"}, "fixture não preparada")
            value = phase(a.fixture, a.profile, a.phase)
        else:
            require(a.fixture is None, "bancada cria sua própria fixture")
            value = run_lab(a.profile, approved=True)
    except RuntimeError as exc:
        print(json.dumps({"executed": False, "reason": str(exc), "homologated": False}))
        return 2
    print(json.dumps(value, ensure_ascii=True, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
