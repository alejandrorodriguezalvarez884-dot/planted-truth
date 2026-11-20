"""CLI: python3 -m ptd <orden>

Órdenes: plant, jobs, check, score, pairs, report, mock, demo, census.
Ninguna imprime la verdad plantada salvo `report --reveal N`.
"""
import argparse
import datetime
import json
import os
import secrets
import shutil
import sys
import tempfile

from . import judge as judge_mod
from . import mock, pairs as pairs_mod, plant, report, score
from .seal import seal, unseal

PRESETS = {
    "mini": {"docs": 3, "kinds": ["A"],
             "reviewers": ["revisor-haiku", "revisor-sonnet", "revisor-opus"],
             "judges": ["juez-sonnet"], "max_base": 6, "versions": ["orig", "minus", "plus"]},
    "piloto": {"docs": 6, "kinds": ["A", "B", "clean"],
               "reviewers": ["revisor-haiku", "revisor-sonnet", "revisor-opus"],
               "judges": ["juez-sonnet", "juez-opus"], "max_base": 12,
               "versions": ["orig", "minus", "plus", "swap"]},
}


def _p(work, *parts):
    return os.path.join(work, *parts)


def _manifest(work):
    path = _p(work, "manifest.json")
    if not os.path.exists(path):
        sys.exit("No hay tanda en '%s'. Empieza con: python3 -m ptd plant --preset mini" % work)
    with open(path, encoding="utf-8") as fh:
        return json.load(fh)


def _save_manifest(work, m):
    with open(_p(work, "manifest.json"), "w", encoding="utf-8") as fh:
        json.dump(m, fh, ensure_ascii=False, indent=1)


def _key(work):
    return unseal(_p(work, "sealed", "key.bin"))


def review_jobs(work, m, pending=False):
    jobs = []
    for agent in m["reviewers"]:
        for v in m["variants"]:
            out = "%s/reviews/%s/%s.json" % (work, agent, v["id"])
            if pending and score.load_findings(out)[1] == "ok":
                continue
            # rutas absolutas: las herramientas Read y Write de los subagentes las exigen
            jobs.append({"agent": agent, "prompt": "Contract file: %s\nOutput file: %s" % (
                os.path.abspath(v["path"]), os.path.abspath(out))})
    return jobs


def judge_jobs(work, m, pending=False):
    jobs = []
    for judge in m["judges"]:
        for j in m.get("judge_jobs", []):
            out = "%s/judge/out/%s/%s.json" % (work, judge, j)
            if pending and judge_mod.load_judgment(out) is not None:
                continue
            jobs.append({"agent": judge, "prompt": "Job file: %s\nOutput file: %s" % (
                os.path.abspath("%s/judge/in/%s.json" % (work, j)), os.path.abspath(out))})
    return jobs


def cmd_plant(a):
    preset = dict(PRESETS[a.preset])
    if a.docs:
        preset["docs"] = a.docs
    if a.kinds:
        preset["kinds"] = a.kinds.split(",")
    if a.reviewers:
        preset["reviewers"] = a.reviewers.split(",")
    if a.judges:
        preset["judges"] = a.judges.split(",")
    if os.path.exists(_p(a.work, "manifest.json")) and not a.force:
        sys.exit("Ya hay una tanda en '%s'. Usa --force para sustituirla." % a.work)
    if os.path.isdir(a.work):
        shutil.rmtree(a.work)
    seed = a.seed if a.seed is not None else secrets.randbelow(10 ** 9)
    variants, key = plant.plant_run(a.contracts, preset["docs"], preset["kinds"], seed)
    if not variants:
        sys.exit("Ningún contrato de '%s' da para plantar." % a.contracts)
    os.makedirs(_p(a.work, "variants"), exist_ok=True)
    mv = []
    for vid, text in variants:
        path = "%s/variants/%s.txt" % (a.work, vid)
        with open(path, "w", encoding="utf-8") as fh:
            fh.write(text)
        mv.append({"id": vid, "path": path, "chars": len(text), "lines": text.count("\n") + 1})
    for agent in preset["reviewers"]:
        os.makedirs(_p(a.work, "reviews", agent), exist_ok=True)
    for j in preset["judges"]:
        os.makedirs(_p(a.work, "judge", "out", j), exist_ok=True)
    os.makedirs(_p(a.work, "judge", "in"), exist_ok=True)
    seal({"seed": seed, "variants": key}, _p(a.work, "sealed", "key.bin"))
    run_id = datetime.datetime.now(datetime.timezone.utc).strftime("%Y%m%d-%H%M") + "-" + a.preset
    m = {"run_id": run_id, "preset": a.preset, "variants": mv, "reviewers": preset["reviewers"],
         "judges": preset["judges"], "max_base": preset["max_base"], "versions": preset["versions"],
         "mock": False}
    _save_manifest(a.work, m)
    n_pl = sum(s["planted"] for v in key.values() for s in v["slots"])
    n_docs = len({v["doc"] for v in key.values()})
    print("Tanda %s: %d contratos, %d variantes, %d defectos plantados (sellados)." % (
        run_id, n_docs, len(mv), n_pl))
    print("Trabajos de revisión: %d. Siguiente: python3 -m ptd jobs reviews" % (
        len(mv) * len(preset["reviewers"])))


def cmd_jobs(a):
    m = _manifest(a.work)
    jobs = review_jobs(a.work, m, a.pending) if a.what == "reviews" else judge_jobs(a.work, m, a.pending)
    print(json.dumps(jobs, ensure_ascii=False, indent=1))
    print("# %d trabajos (%s)" % (len(jobs), "pendientes" if a.pending else "todos"), file=sys.stderr)


def cmd_check(a):
    m = _manifest(a.work)
    st = {"ok": 0, "falta": 0, "invalido": 0}
    for agent in m["reviewers"]:
        for v in m["variants"]:
            st[score.load_findings("%s/reviews/%s/%s.json" % (a.work, agent, v["id"]))[1]] += 1
    print("Revisiones: %d ok, %d faltan, %d inválidas." % (st["ok"], st["falta"], st["invalido"]))
    if m.get("judge_jobs"):
        tot = len(m["judge_jobs"]) * len(m["judges"])
        pend = len(judge_jobs(a.work, m, pending=True))
        print("Veredictos del juez: %d ok, %d pendientes." % (tot - pend, pend))
    else:
        print("Pares del juez: sin generar todavía (python3 -m ptd pairs).")


def _score(work, m):
    key = _key(work)["variants"]
    results = score.score_run(work, key, m["reviewers"])
    seal(results, _p(work, "sealed", "score.bin"))
    return key, results


def cmd_score(a):
    m = _manifest(a.work)
    key, results = _score(a.work, m)
    obs = score.observations(key, results)
    for agent in m["reviewers"]:
        pl = [o for o in obs if o["agent"] == agent and o["planted"]]
        ph = [o for o in obs if o["agent"] == agent and not o["planted"]]
        print("%s: %d/%d plantados cazados, %d/%d falsas alarmas en controles." % (
            agent, sum(o["flagged"] for o in pl), len(pl), sum(o["flagged"] for o in ph), len(ph)))
    print("Siguiente: python3 -m ptd pairs")


def cmd_pairs(a):
    m = _manifest(a.work)
    key, results = _score(a.work, m)
    seed = _key(a.work)["seed"]
    shutil.rmtree(_p(a.work, "judge", "in"), ignore_errors=True)
    jids, sealed = pairs_mod.build_pairs(
        a.work, key, results, seed, max_base=a.max_base or m["max_base"],
        versions=(a.versions.split(",") if a.versions else m["versions"]))
    seal(sealed, _p(a.work, "sealed", "pairs.bin"))
    m["judge_jobs"] = jids
    _save_manifest(a.work, m)
    print("Pares del juez: %d trabajos por juez, %d jueces. Siguiente: python3 -m ptd jobs judges" % (
        len(jids), len(m["judges"])))
    if not jids:
        print("Ninguna revisión cazó un plantado: no hay pares que construir.")


def _report(work, m, reveal):
    key, results = _score(work, m)
    rows, missing = None, 0
    ppath = _p(work, "sealed", "pairs.bin")
    if os.path.exists(ppath):
        rows, missing = judge_mod.analyze(work, key, results, unseal(ppath), m["judges"])
        rows = [r for r in rows if r["scores"]]
    return report.build(m, key, results, rows, missing, reveal)


def cmd_report(a):
    m = _manifest(a.work)
    text = _report(a.work, m, a.reveal)
    with open(_p(a.work, "report.md"), "w", encoding="utf-8") as fh:
        fh.write(text)
    if a.save:
        os.makedirs("results", exist_ok=True)
        dst = os.path.join("results", m["run_id"] + ".md")
        with open(dst, "w", encoding="utf-8") as fh:
            fh.write(text)
        print("(guardado en %s)\n" % dst, file=sys.stderr)
    print(text)


def cmd_mock(a):
    m = _manifest(a.work)
    sealed = _key(a.work)
    if a.what == "reviews":
        n = mock.mock_reviews(a.work, sealed["variants"], m["reviewers"], sealed["seed"])
    else:
        ppath = _p(a.work, "sealed", "pairs.bin")
        if not os.path.exists(ppath):
            sys.exit("Primero: python3 -m ptd pairs")
        n = mock.mock_judges(a.work, sealed["variants"], unseal(ppath), m["judges"], sealed["seed"])
    m["mock"] = True
    _save_manifest(a.work, m)
    print("Escritas %d salidas SIMULADAS (%s)." % (n, a.what))


def cmd_demo(a):
    tmp = tempfile.mkdtemp(prefix="ptd-demo-")
    ns = argparse.Namespace(work=os.path.join(tmp, "work"), preset=a.preset, docs=None, kinds=None,
                            reviewers=None, judges=None, seed=a.seed, contracts=a.contracts,
                            force=True, what=None, pending=False, max_base=None, versions=None,
                            reveal=3, save=False)
    cmd_plant(ns)
    ns.what = "reviews"
    cmd_mock(ns)
    cmd_score(ns)
    cmd_pairs(ns)
    ns.what = "judges"
    cmd_mock(ns)
    print()
    cmd_report(ns)
    shutil.rmtree(tmp, ignore_errors=True)


def cmd_census(a):
    docs = plant.load_docs(a.contracts)
    print("%-34s %7s %5s %5s %5s %5s" % ("contrato", "chars", "secc", "xref", "wd", "term"))
    for name, text in docs.items():
        c = plant.census(text)
        print("%-34s %7d %5d %5d %5d %5d" % (name[:34], len(text), c["headings"], len(c["xref"]),
                                             len(c["wd"]), len(c["term"])))


def main(argv=None):
    ap = argparse.ArgumentParser(prog="ptd", description="Verdad plantada: plantar, puntuar, informar.")
    ap.add_argument("--work", default="work", help="carpeta de la tanda (por defecto: work)")
    ap.add_argument("--contracts", default="data/contracts", help="carpeta con contratos .txt")
    sub = ap.add_subparsers(dest="cmd", required=True)

    s = sub.add_parser("plant", help="genera variantes y sella la clave")
    s.add_argument("--preset", choices=sorted(PRESETS), default="mini")
    s.add_argument("--docs", type=int)
    s.add_argument("--kinds", help="A,B,clean")
    s.add_argument("--reviewers")
    s.add_argument("--judges")
    s.add_argument("--seed", type=int)
    s.add_argument("--force", action="store_true")
    s.set_defaults(fn=cmd_plant)

    s = sub.add_parser("jobs", help="lista trabajos para subagentes (JSON)")
    s.add_argument("what", choices=["reviews", "judges"])
    s.add_argument("--pending", action="store_true")
    s.set_defaults(fn=cmd_jobs)

    s = sub.add_parser("check", help="estado de las salidas")
    s.set_defaults(fn=cmd_check)

    s = sub.add_parser("score", help="puntúa las revisiones contra la clave sellada")
    s.set_defaults(fn=cmd_score)

    s = sub.add_parser("pairs", help="construye los pares controlados del juez")
    s.add_argument("--max-base", type=int)
    s.add_argument("--versions", help="orig,minus,plus,swap")
    s.set_defaults(fn=cmd_pairs)

    s = sub.add_parser("report", help="informe final en markdown")
    s.add_argument("--reveal", type=int, default=0, help="enseña N ejemplos de defectos plantados")
    s.add_argument("--save", action="store_true", help="copia el informe a results/")
    s.set_defaults(fn=cmd_report)

    s = sub.add_parser("mock", help="rellena salidas con agentes SIMULADOS")
    s.add_argument("what", choices=["reviews", "judges"])
    s.set_defaults(fn=cmd_mock)

    s = sub.add_parser("demo", help="tanda completa simulada en una carpeta temporal")
    s.add_argument("--preset", choices=sorted(PRESETS), default="mini")
    s.add_argument("--seed", type=int, default=12)
    s.set_defaults(fn=cmd_demo)

    s = sub.add_parser("census", help="cuántos huecos ofrece cada contrato")
    s.set_defaults(fn=cmd_census)

    a = ap.parse_args(argv)
    a.fn(a)


if __name__ == "__main__":
    main()
