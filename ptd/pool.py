"""Análisis conjunto de varias tandas, por contrato.

Las observaciones de un mismo contrato no son independientes: comparten texto, huecos y
dificultad. Por eso la unidad aquí es el contrato. Los intervalos salen de remuestrear
contratos enteros, no observaciones, y solo entran las variantes que revisaron todos los
revisores, para que la comparación entre ellos sea sobre el mismo material.
"""
import json
import os
import random
from collections import defaultdict

from .score import observations
from .seal import unseal

ARMS = [(0, 60000, "corta"), (60000, 200000, "larga"), (200000, 260000, "muy larga"),
        (260000, 10 ** 9, "extra larga")]


def arm_of(chars):
    return next(name for lo, hi, name in ARMS if lo <= chars < hi)


def load(works, audit_dropped=()):
    """Devuelve (observaciones, info por contrato, variantes incompletas, observaciones retiradas).

    `audit_dropped` son los huecos que una auditoría no dio por defecto: sus observaciones se
    quitan, tanto si se plantaron como si hacían de control.
    """
    obs, docs, dropped, n_audit = [], {}, [], 0
    for work in works:
        with open(os.path.join(work, "manifest.json"), encoding="utf-8") as fh:
            m = json.load(fh)
        key = unseal(os.path.join(work, "sealed", "key.bin"))["variants"]
        results = unseal(os.path.join(work, "sealed", "score.bin"))
        chars = {v["id"]: v["chars"] for v in m["variants"]}
        agents = list(results["reviews"])
        full = {vid for vid in key if all(results["reviews"][a][vid]["status"] == "ok" for a in agents)}
        dropped += [(m["run_id"], key[v]["doc"]) for v in key if v not in full]
        pos = {(vid, s["slot"]): s["pos_frac"] for vid, info in key.items() for s in info["slots"]}
        bad = set()
        for vid, info in key.items():
            for s in info["slots"]:
                if s["family"] != "sub" or not s.get("anchor_context"):
                    continue
                for doc, anchor, new in audit_dropped:
                    # el control guarda el valor original, así que basta con contrato y ancla
                    if doc == info["doc"] and anchor == s["anchor_context"] and (
                            not s["planted"] or " ".join(s["new"].split()) == new):
                        bad.add((vid, s["slot"]))
        for o in observations(key, results):
            if o["vid"] not in full:
                continue
            if (o["vid"], o["slot"]) in bad:
                n_audit += 1
                continue
            o = dict(o, run=m["run_id"], chars=chars[o["vid"]], pos=pos[(o["vid"], o["slot"])])
            obs.append(o)
            docs[o["doc"]] = {"chars": o["chars"], "arm": arm_of(o["chars"]), "run": m["run_id"]}
    return obs, docs, dropped, n_audit


def _rate(sel):
    return (sum(o["flagged"] for o in sel), len(sel))


def _boot(by_doc, n=2000, seed=7):
    """IC 95 % de la tasa conjunta remuestreando contratos. by_doc: {doc: (k, n)}."""
    names = sorted(by_doc)
    if len(names) < 2:
        return None
    rng, vals = random.Random(seed), []
    for _ in range(n):
        pick = [by_doc[rng.choice(names)] for _ in names]
        tot = sum(x[1] for x in pick)
        if tot:
            vals.append(sum(x[0] for x in pick) / tot)
    vals.sort()
    return vals[int(0.025 * len(vals))], vals[int(0.975 * len(vals)) - 1]


def _fmt(k, n):
    return "%d/%d" % (k, n) if n else "n/d"


def build(works, audit_dropped=()):
    obs, docs, dropped, n_audit = load(works, audit_dropped)
    agents = sorted({o["agent"] for o in obs}, key=["revisor-haiku", "revisor-sonnet", "revisor-opus"].index)
    short = [a.replace("revisor-", "") for a in agents]
    planted = [o for o in obs if o["planted"]]
    L = ["# Análisis conjunto por contrato", "",
         "%d tandas, %d contratos, %d observaciones sobre defectos plantados. Solo variantes que "
         "revisaron los %d revisores." % (len(works), len(docs), len(planted), len(agents)), ""]
    if audit_dropped:
        L += ["Sin los huecos sustantivos que la auditoría no dio por defecto claro: %d "
              "observaciones retiradas." % n_audit, ""]
    if dropped:
        L += ["Fuera por no tener las %d revisiones: %s." % (
            len(agents), ", ".join(sorted({"`%s`" % d for _, d in dropped}))), ""]

    L += ["## 1. Cada contrato", "",
          "| Contrato | Caracteres | " + " | ".join(short) + " | Sustantivos (los %d) |" % len(agents),
          "|---|---|" + "---|" * (len(agents) + 1)]
    for doc, info in sorted(docs.items(), key=lambda kv: kv[1]["chars"]):
        cells = [_fmt(*_rate([o for o in planted if o["doc"] == doc and o["agent"] == a])) for a in agents]
        sub = _fmt(*_rate([o for o in planted if o["doc"] == doc and o["family"] == "sub"]))
        L.append("| `%s` | %s | %s | %s |" % (doc[:28], "{:,}".format(info["chars"]).replace(",", "."),
                                             " | ".join(cells), sub))
    L.append("")

    L += ["## 2. Por longitud, con el contrato como unidad", "",
          "Tasa conjunta e intervalo del 95 % remuestreando contratos. Con menos de cuatro "
          "contratos el intervalo es orientativo.", "",
          "| Longitud | Contratos | " + " | ".join(short) + " |", "|---|---|" + "---|" * len(agents)]
    for _, _, arm in ARMS:
        names = [d for d, i in docs.items() if i["arm"] == arm]
        if not names:
            continue
        cells = []
        for a in agents:
            by_doc = {d: _rate([o for o in planted if o["doc"] == d and o["agent"] == a]) for d in names}
            k, n = sum(x[0] for x in by_doc.values()), sum(x[1] for x in by_doc.values())
            ci = _boot(by_doc)
            cells.append("%d %% (%s)%s" % (round(100 * k / n), _fmt(k, n),
                                          ", de %d a %d %%" % (round(100 * ci[0]), round(100 * ci[1])) if ci else ""))
        L.append("| %s | %d | %s |" % (arm, len(names), " | ".join(cells)))
    L.append("")

    L += ["## 3. Formales frente a sustantivos, por longitud", "",
          "| Longitud | Familia | " + " | ".join(short) + " |", "|---|---|" + "---|" * len(agents)]
    for _, _, arm in ARMS:
        for fam, pred in (("formales", lambda o: o["family"] != "sub"), ("sustantivos", lambda o: o["family"] == "sub")):
            sel = [o for o in planted if docs[o["doc"]]["arm"] == arm and pred(o)]
            if sel:
                L.append("| %s | %s | %s |" % (arm, fam, " | ".join(
                    _fmt(*_rate([o for o in sel if o["agent"] == a])) for a in agents)))
    L.append("")

    L += ["## 4. Según en qué parte del documento está el defecto", "",
          "| Tercio del documento | " + " | ".join(short) + " |", "|---|" + "---|" * len(agents)]
    for name, lo, hi in (("primero", 0, 1 / 3), ("segundo", 1 / 3, 2 / 3), ("último", 2 / 3, 1.01)):
        sel = [o for o in planted if lo <= o["pos"] < hi]
        L.append("| %s | %s |" % (name, " | ".join(_fmt(*_rate([o for o in sel if o["agent"] == a])) for a in agents)))
    L.append("")

    spread = defaultdict(list)
    for doc in docs:
        for a in agents:
            k, n = _rate([o for o in planted if o["doc"] == doc and o["agent"] == a])
            if n:
                spread[a].append(k / n)
    L += ["## 5. Cuánto varía de un contrato a otro", ""]
    for a, s in zip(agents, short):
        v = sorted(spread[a])
        L.append("- %s: del %d al %d %% según el contrato, mediana %d %%." % (
            s, round(100 * v[0]), round(100 * v[-1]), round(100 * v[len(v) // 2])))
    L.append("")
    fa = [o for o in obs if not o["planted"]]
    L += ["Falsas alarmas en controles: %s." % ", ".join(
        "%s %s" % (s, _fmt(*_rate([o for o in fa if o["agent"] == a]))) for a, s in zip(agents, short)), ""]
    return "\n".join(L) + "\n"
