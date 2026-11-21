"""CLI: python3 -m ptd <orden>

Órdenes: plant, jobs, check, score, pairs, report, mock, demo, census, gaps, pool, recap, compare,
reliability.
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

from . import gaps as gaps_mod
from . import judge as judge_mod
from . import dentro, humana, mock, pairs as pairs_mod, plant, pool, report, score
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
    library, lib_stats = (None, None) if a.no_sub else gaps_mod.load_library(a.library)
    exclude = [x for x in (a.exclude or "").split(",") if x]
    variants, key = plant.plant_run(a.contracts, preset["docs"], preset["kinds"], seed,
                                    library=library, exclude=exclude)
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
    if lib_stats:
        m["library"] = {k: lib_stats[k] for k in ("mock", "proposer", "validators", "docs",
                                                  "candidates", "accepted", "decoys", "decoys_accepted")}
    _save_manifest(a.work, m)
    n_pl = sum(s["planted"] for v in key.values() for s in v["slots"])
    n_docs = len({v["doc"] for v in key.values()})
    print("Tanda %s: %d contratos, %d variantes, %d defectos plantados (sellados)." % (
        run_id, n_docs, len(mv), n_pl))
    if library is not None:
        n_sub = sum(s["planted"] and s["family"] == "sub" for v in key.values() for s in v["slots"])
        print("De ellos, %d sustantivos de la biblioteca%s '%s'." % (
            n_sub, " SIMULADA" if lib_stats.get("mock") else "", a.library))
        if n_docs < preset["docs"]:
            print("Aviso: solo %d contratos tienen huecos sustantivos válidos (se pedían %d)." % (
                n_docs, preset["docs"]))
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
    results = score.score_run(work, key, m["reviewers"], m.get("max_findings", score.MAX_FINDINGS))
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
        versions=(a.versions.split(",") if a.versions else m["versions"]),
        cap=m.get("max_findings", score.MAX_FINDINGS))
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
    if a.what == "gaps":
        st = gaps_mod.mock_library(a.library, plant.load_docs(a.contracts))
        print("Biblioteca SIMULADA en '%s': %d huecos en %d contratos." % (
            a.library, st["accepted"], st["docs_with_gaps"]))
        return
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
                            reveal=3, save=False, library=os.path.join(tmp, "library"),
                            no_sub=not a.sub, exclude=None)
    if a.sub:
        ns.what = "gaps"
        cmd_mock(ns)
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


def _gap_stats(st):
    print("Candidatos editables: %d, aceptados por todos los validadores: %d." % (
        st["candidates"], st["accepted"]))
    print("Señuelos aceptados: %d/%d." % (st["decoys_accepted"], st["decoys"]))
    for v, by in st["by_validator"].items():
        print("  %s da por ligados %d/%d candidatos y %d/%d señuelos." % (
            v, by["real"][0], by["real"][1], by["decoy"][0], by["decoy"][1]))
    print("Contratos con algún hueco: %d/%d. Huecos por contrato: %s." % (
        st["docs_with_gaps"], st["docs"], st["per_doc"]))
    if st["docs_missing_verdicts"]:
        print("Faltan veredictos de %d contratos: python3 -m ptd gaps jobs validate --pending" %
              st["docs_missing_verdicts"])


def cmd_recap(a):
    """La misma tanda, mismas variantes y misma clave, con otro instrumento de revisión."""
    src = _manifest(a.source)
    if os.path.exists(_p(a.work, "manifest.json")) and not a.force:
        sys.exit("Ya hay una tanda en '%s'. Usa --force para sustituirla." % a.work)
    if os.path.isdir(a.work):
        shutil.rmtree(a.work)
    want = set(a.variants.split(",")) if a.variants else {v["id"] for v in src["variants"]}
    sealed = _key(a.source)
    keep = {v: info for v, info in sealed["variants"].items() if v in want}
    if not keep:
        sys.exit("Ninguna de esas variantes está en '%s'." % a.source)
    os.makedirs(_p(a.work, "variants"), exist_ok=True)
    mv = []
    for v in src["variants"]:
        if v["id"] in keep:
            path = "%s/variants/%s.txt" % (a.work, v["id"])
            # la carpeta de origen puede haberse renombrado desde que se plantó
            shutil.copyfile(_p(a.source, "variants", v["id"] + ".txt"), path)
            mv.append(dict(v, path=path))
    reviewers = a.reviewers.split(",")
    for agent in reviewers:
        os.makedirs(_p(a.work, "reviews", agent), exist_ok=True)
    for j in src["judges"]:
        os.makedirs(_p(a.work, "judge", "out", j), exist_ok=True)
    os.makedirs(_p(a.work, "judge", "in"), exist_ok=True)
    seal({"seed": sealed["seed"], "variants": keep}, _p(a.work, "sealed", "key.bin"))
    m = dict(src, run_id="%s-%s" % (src["run_id"], a.tag or "tope%d" % a.max_findings), variants=mv,
             reviewers=reviewers,
             max_findings=a.max_findings, recap_of=src["run_id"])
    m.pop("judge_jobs", None)
    _save_manifest(a.work, m)
    print("Tanda %s: %d variantes de %s, tope de %d hallazgos, revisores %s." % (
        m["run_id"], len(mv), src["run_id"], a.max_findings, ", ".join(reviewers)))
    print("Trabajos de revisión: %d. Siguiente: python3 -m ptd --work %s jobs reviews" % (
        len(mv) * len(reviewers), a.work))


def cmd_compare(a):
    for w in a.base + a.other:
        _score(w, _manifest(w))
    dropped = set()
    for lib in a.libraries or []:
        dropped |= gaps_mod.audit_dropped(lib)
    text = pool.compare(a.base, a.other, dropped)
    if a.out:
        with open(a.out, "w", encoding="utf-8") as fh:
            fh.write(text)
        print("(guardado en %s)\n" % a.out, file=sys.stderr)
    print(text)


def cmd_reliability(a):
    for w in a.works:
        _score(w, _manifest(w))
    dropped = set()
    for lib in a.libraries or []:
        dropped |= gaps_mod.audit_dropped(lib)
    text = pool.reliability(a.works, dropped)
    if a.out:
        with open(a.out, "w", encoding="utf-8") as fh:
            fh.write(text)
        print("(guardado en %s)\n" % a.out, file=sys.stderr)
    print(text)


def cmd_dentro(a):
    if a.action == "report":
        if not a.long or not a.short:
            sys.exit("Faltan --long y --short.")
        for w in a.long + a.short:
            _score(w, _manifest(w))
        dropped = set()
        for lib in a.libraries or []:
            dropped |= gaps_mod.audit_dropped(lib)
        info = []
        for w in a.long:
            for i in _manifest(w).get("within", {}).get("docs", []):
                if i["doc"] not in {x["doc"] for x in info}:
                    info.append(i)
        text = dentro.report(a.long, a.short, dropped, info)
        if a.out:
            with open(a.out, "w", encoding="utf-8") as fh:
                fh.write(text)
            print("(guardado en %s)\n" % a.out, file=sys.stderr)
        print(text)
        return
    library, lib_stats = (None, None) if a.no_sub else gaps_mod.load_library(a.library)
    seed = a.seed if a.seed is not None else secrets.randbelow(10 ** 9)
    split = lambda x: [y for y in (x or "").split(",") if y]
    ones = dentro.plant_within(a.contracts, library, seed, split(a.only), split(a.exclude), a.docs)
    if not ones:
        sys.exit("Ningún contrato de '%s' da para plantar dentro del prefijo." % a.contracts)
    reviewers = (a.reviewers or ",".join(PRESETS["mini"]["reviewers"])).split(",")
    stamp = datetime.datetime.now(datetime.timezone.utc).strftime("%Y%m%d-%H%M")
    for arm in dentro.ARMS:
        work = "%s-%s" % (a.work, arm)
        if os.path.exists(_p(work, "manifest.json")) and not a.force:
            sys.exit("Ya hay una tanda en '%s'. Usa --force para sustituirla." % work)
        if os.path.isdir(work):
            shutil.rmtree(work)
        os.makedirs(_p(work, "variants"))
        mv, key = [], {}
        for one in ones:
            path = "%s/variants/%s.txt" % (work, one["vid"])
            with open(path, "w", encoding="utf-8") as fh:
                fh.write(one[arm])
            mv.append({"id": one["vid"], "path": path, "chars": len(one[arm]), "lines": one[arm].count("\n") + 1})
            key[one["vid"]] = {"doc": one["doc"], "kind": one["kind"], "slots": one["key"][arm]}
        for agent in reviewers:
            os.makedirs(_p(work, "reviews", agent), exist_ok=True)
        os.makedirs(_p(work, "judge", "in"), exist_ok=True)
        seal({"seed": seed, "variants": key}, _p(work, "sealed", "key.bin"))
        _save_manifest(work, {"run_id": "%s-dentro-%s" % (stamp, arm), "preset": "dentro", "variants": mv,
                              "reviewers": reviewers, "judges": [], "max_base": 0, "versions": [],
                              "mock": False, "within": {"arm": arm, "docs": [o["info"] for o in ones]}})
    print("Dentro del contrato: %d contratos, las mismas variantes en '%s-entero' y '%s-recortado'." % (
        len(ones), a.work, a.work))
    for o in ones:
        i = o["info"]
        print("  %-40s %7d -> %7d caracteres, %d plantados (%d sustantivos), %d referencias colgando" % (
            i["doc"][:40], i["chars_entero"], i["chars_recortado"], i["planted"], i["sub"], i["dangling"]))
    print("Trabajos de revisión por pasada: %d. Siguiente: python3 -m ptd --work %s-entero jobs reviews" % (
        2 * len(ones) * len(reviewers), a.work))


def _pairs(a):
    out = []
    for spec in a.pairs or ["%s=%s" % (a.library, a.contracts)]:
        lib, _, docs = spec.partition("=")
        out.append((lib, docs or None))
    return out


def cmd_humana(a):
    pairs = _pairs(a)
    if a.action == "build":
        for w in a.works or []:
            _score(w, _manifest(w))
        st = humana.build(pairs, a.works or [], a.out)
        print("Página de auditoría en %s: %d tarjetas (%s). %d con contexto del contrato." % (
            os.path.join(a.out, "index.html"), st["n"],
            ", ".join("%s %d" % kv for kv in sorted(st["groups"].items())), st["with_context"]))
        print("Es para una persona: contiene la clave. Versión %s." % st["hash"])
        return
    code = a.code
    if a.code_file:
        with open(a.code_file, encoding="utf-8") as fh:
            code = fh.read()
    if not code:
        sys.exit("Falta el código: --code o --code-file.")
    try:
        st = humana.apply(code, a.out, pairs)
    except ValueError as e:
        sys.exit("No puedo leer el código: %s" % e)
    print("Auditoría humana: %d de %d tarjetas contestadas, %d con nota." % (st["answered"], st["n"], st["notes"]))
    for name, g in sorted(st["groups"].items()):
        print("  %-10s %d vistas: %d sí, %d no, %d dudosas" % (name, g["n"], g["defect"], g["not_defect"], g["unsure"]))
    print("De los que el auditor confirmó, la persona confirma %d/%d." % tuple(st["fable_confirmed"]))
    print("De los que el auditor retiró, la persona también los retira %d/%d (da por defecto %d)." % (
        st["fable_rejected"][0], st["fable_rejected"][1], st["restorable"]))
    for name, n in sorted(st["dropped"].items()):
        print("  %-22s %d huecos que la persona no da por defecto" % (name, n))
    print("Las notas están en %s. Contienen la clave." % os.path.join(a.out, "notas-humanas.md"))


def cmd_pool(a):
    for w in a.works:
        _score(w, _manifest(w))   # deja la puntuación al día antes de juntar
    dropped = set()
    for lib in a.libraries or []:
        dropped |= gaps_mod.audit_dropped(lib)
    text = pool.build(a.works, dropped)
    if a.out:
        with open(a.out, "w", encoding="utf-8") as fh:
            fh.write(text)
        print("(guardado en %s)\n" % a.out, file=sys.stderr)
    print(text)


def cmd_gaps(a):
    lib = a.library
    docs = plant.load_docs(a.contracts)
    if a.action == "jobs":
        jobs = (gaps_mod.propose_jobs(lib, docs, a.contracts, a.pending, a.inline) if a.what == "propose"
                else gaps_mod.audit_jobs(lib, a.pending, a.inline) if a.what == "audit"
                else gaps_mod.validate_jobs(lib, a.pending, a.inline))
        print(json.dumps(jobs, ensure_ascii=False, indent=1))
        print("# %d trabajos (%s)" % (len(jobs), "pendientes" if a.pending else "todos"), file=sys.stderr)
    elif a.action == "ingest":
        st = gaps_mod.ingest(lib, docs, a.contracts)
        print("Propuestas leídas: %d. Candidatos editables: %d. Señuelos añadidos: %d." % (
            st["proposed"], st["editable"], st["decoys"]))
        for why, n in sorted(st["rejected"].items()):
            print("  descartadas por %s: %d" % (why, n))
        for doc, (nc, nd) in sorted(st["per_doc"].items()):
            print("  %-50s %d candidatos, %d señuelos" % (doc[:50], nc, nd))
        if st["docs_pending"]:
            print("Contratos sin propuesta válida: %d (python3 -m ptd gaps jobs propose --pending)" %
                  st["docs_pending"])
        print("Siguiente: python3 -m ptd gaps jobs validate")
    elif a.action == "accept":
        _gap_stats(gaps_mod.accept(lib))
        print("Siguiente: python3 -m ptd gaps audit, y después python3 -m ptd plant ...")
    elif a.action == "audited":
        st = gaps_mod.apply_audit(lib)
        tot = st["confirmed"] + st["rejected"] + st["unsure"]
        print("Auditados %d huecos de %d contratos: %d confirmados, %d no son defecto, %d dudosos." % (
            tot, st["docs"], st["confirmed"], st["rejected"], st["unsure"]))
        print("Señuelos que el auditor dio por defecto: %d/%d." % (st["decoys_flagged"], st["decoys"]))
        print("Propuestas que los validadores habían rechazado y el auditor da por defecto: %d/%d." %
              tuple(st["validator_rejects_flagged"]))
        for doc, (k, n) in sorted(st["per_doc"].items()):
            print("  %-50s %d/%d confirmados" % (doc[:50], k, n))
        if st["docs_missing"]:
            print("Contratos sin auditar: %d (python3 -m ptd gaps jobs audit --pending)" % st["docs_missing"])
        print("Lo retirado, con el motivo, está en %s. Contiene la clave." % os.path.join(lib, "audit-rechazados.md"))
    elif a.action == "audit":
        text, n, tot = gaps_mod.audit(lib, a.n)
        path = os.path.join(lib, "audit.md")
        with open(path, "w", encoding="utf-8") as fh:
            fh.write(text)
        print("Muestra de %d de %d huecos en %s. Es para una persona: contiene la clave." % (n, tot, path))
    else:
        _, st = gaps_mod.load_library(lib)
        if st is None:
            sys.exit("No hay biblioteca en '%s'. Empieza con: python3 -m ptd gaps jobs propose" % lib)
        if st.get("mock"):
            print("Biblioteca SIMULADA.")
        _gap_stats(st)


def main(argv=None):
    ap = argparse.ArgumentParser(prog="ptd", description="Verdad plantada: plantar, puntuar, informar.")
    ap.add_argument("--work", default="work", help="carpeta de la tanda (por defecto: work)")
    ap.add_argument("--contracts", default="data/contracts", help="carpeta con contratos .txt")
    ap.add_argument("--library", default="library",
                    help="carpeta de la biblioteca de huecos sustantivos (por defecto: library)")
    sub = ap.add_subparsers(dest="cmd", required=True)

    s = sub.add_parser("plant", help="genera variantes y sella la clave")
    s.add_argument("--preset", choices=sorted(PRESETS), default="mini")
    s.add_argument("--docs", type=int)
    s.add_argument("--kinds", help="A,B,clean")
    s.add_argument("--reviewers")
    s.add_argument("--judges")
    s.add_argument("--seed", type=int)
    s.add_argument("--force", action="store_true")
    s.add_argument("--no-sub", action="store_true", help="no usa la biblioteca de sustantivos")
    s.add_argument("--exclude", help="prefijos de contratos que no entran, separados por comas")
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
    s.add_argument("what", choices=["reviews", "judges", "gaps"])
    s.set_defaults(fn=cmd_mock)

    s = sub.add_parser("demo", help="tanda completa simulada en una carpeta temporal")
    s.add_argument("--preset", choices=sorted(PRESETS), default="mini")
    s.add_argument("--seed", type=int, default=12)
    s.add_argument("--sub", action="store_true", help="incluye sustantivos de una biblioteca simulada")
    s.set_defaults(fn=cmd_demo)

    s = sub.add_parser("census", help="cuántos huecos ofrece cada contrato")
    s.set_defaults(fn=cmd_census)

    s = sub.add_parser("pool", help="análisis conjunto de varias tandas, por contrato")
    s.add_argument("works", nargs="+", help="carpetas de tanda (work-...)")
    s.add_argument("--out", help="guarda el resultado en este fichero")
    s.add_argument("--libraries", nargs="*", help="bibliotecas auditadas: sus huecos retirados no cuentan")
    s.set_defaults(fn=cmd_pool)

    s = sub.add_parser("recap", help="repite una tanda con otro instrumento sobre las mismas variantes")
    s.add_argument("--from", dest="source", required=True, help="carpeta de la tanda original")
    s.add_argument("--variants", help="ids de variante separados por comas (por defecto, todas)")
    s.add_argument("--reviewers", default="revisor30-haiku,revisor30-sonnet,revisor30-opus")
    s.add_argument("--max-findings", type=int, default=30)
    s.add_argument("--tag", help="sufijo del nombre de la tanda (por defecto, topeN)")
    s.add_argument("--force", action="store_true")
    s.set_defaults(fn=cmd_recap)

    s = sub.add_parser("dentro", help="los mismos defectos en el contrato entero y en su primera parte")
    s.add_argument("action", choices=["plant", "report"])
    s.add_argument("--docs", type=int)
    s.add_argument("--seed", type=int)
    s.add_argument("--only", help="prefijos de contrato, separados por comas")
    s.add_argument("--exclude")
    s.add_argument("--reviewers")
    s.add_argument("--no-sub", action="store_true")
    s.add_argument("--force", action="store_true")
    s.add_argument("--long", nargs="*", help="tandas del contrato entero (report)")
    s.add_argument("--short", nargs="*", help="tandas del contrato recortado (report)")
    s.add_argument("--libraries", nargs="*")
    s.add_argument("--out")
    s.set_defaults(fn=cmd_dentro)

    s = sub.add_parser("humana", help="auditoría humana de los huecos desde el móvil")
    s.add_argument("action", choices=["build", "apply"])
    s.add_argument("--pairs", nargs="*", metavar="BIBLIOTECA=CONTRATOS",
                   help="bibliotecas con su carpeta de contratos (por defecto, --library y --contracts)")
    s.add_argument("--works", nargs="*", help="tandas repetidas de las que sacar los controles señalados siempre")
    s.add_argument("--out", default="auditoria")
    s.add_argument("--code", help="código copiado de la página")
    s.add_argument("--code-file")
    s.set_defaults(fn=cmd_humana)

    s = sub.add_parser("reliability", help="varias pasadas de las mismas variantes: cuánto cambia el resultado")
    s.add_argument("works", nargs="+", help="tandas con el mismo instrumento que comparten variantes")
    s.add_argument("--libraries", nargs="*")
    s.add_argument("--out")
    s.set_defaults(fn=cmd_reliability)

    s = sub.add_parser("compare", help="mismas variantes con dos instrumentos, emparejadas")
    s.add_argument("--base", nargs="+", required=True, help="tandas originales")
    s.add_argument("--other", nargs="+", required=True, help="tandas repetidas con recap")
    s.add_argument("--libraries", nargs="*")
    s.add_argument("--out")
    s.set_defaults(fn=cmd_compare)

    s = sub.add_parser("gaps", help="biblioteca de huecos sustantivos: proponer, validar, aceptar")
    g = s.add_subparsers(dest="action", required=True)
    x = g.add_parser("jobs", help="trabajos para subagentes (JSON)")
    x.add_argument("what", choices=["propose", "validate", "audit"])
    x.add_argument("--pending", action="store_true")
    x.add_argument("--inline", action="store_true",
                   help="para sesiones que no tienen cargados los agentes: usa general-purpose "
                        "con las instrucciones dentro del prompt")
    g.add_parser("ingest", help="lee las propuestas y prepara la validación")
    g.add_parser("accept", help="acepta los huecos que todos los validadores confirman")
    g.add_parser("audited", help="aplica la auditoría: se quedan los huecos que el auditor confirma")
    x = g.add_parser("audit", help="escribe una muestra para revisión humana")
    x.add_argument("--n", type=int, default=12)
    g.add_parser("status", help="resumen de la biblioteca")
    s.set_defaults(fn=cmd_gaps)

    a = ap.parse_args(argv)
    a.fn(a)


if __name__ == "__main__":
    main()
