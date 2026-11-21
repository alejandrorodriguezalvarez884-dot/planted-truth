"""Dentro del contrato: los mismos defectos en el contrato entero y en su primera parte.

Se planta sobre un prefijo del contrato, cortado en un encabezado, y la versión entera es esa
misma variante con el resto del contrato detrás sin tocar. Así cada defecto es idéntico y está
en el mismo sitio en las dos versiones: solo cambia cuánto texto viene después.

Lo que el corte podría cambiar se evita al plantar: una referencia fantasma no existe en
ninguna de las dos versiones, un término alterado no aparece en el resto del contrato y un
hueco sustantivo tiene la cifra y el ancla dentro del prefijo.
"""
import random
from collections import defaultdict

from . import plant, pool
from .textutil import normalize

ARMS = ("entero", "recortado")


def dangling(full, cut, heads_full=None):
    """Referencias del prefijo a secciones que existen en el contrato y quedan fuera del corte."""
    heads_full = plant.find_headings(full) if heads_full is None else heads_full
    inside = {k for k, h in heads_full.items() if h["pos"] < cut}
    n = 0
    for m in plant._XREF.finditer(full, 0, cut):
        k = (int(m.group(2)), int(m.group(3)))
        n += k in heads_full and k not in inside
    return n


def _inside(gaps, cut):
    return [g for g in gaps or [] if g["span"][1] <= cut and g["anchor"][1] <= cut]


_HEADISH = plant.re.compile(
    r"\n[ \t]*\n[ \t]*(?=(?:ARTICLE|Article|SECTION|Section|EXHIBIT|Exhibit|SCHEDULE|Schedule)\b"
    r"|\d{1,2}\.(?:\d{1,2}\.?)?[ \t]+\S|[A-Z]\.[ \t]+[A-Z]|[IVX]{1,5}\.[ \t]+[A-Z])")


def cut_candidates(full):
    """Sitios donde se puede cortar: justo antes de un encabezado, numerado o no."""
    cuts = {full.rfind("\n", 0, h["pos"]) + 1 for h in plant.find_headings(full).values()}
    for m in _HEADISH.finditer(full):
        cuts.add(full.rfind("\n", 0, m.end()) + 1)
    return sorted(c for c in cuts if c > 0)


def pick_cut(full, gaps, lo=0.30, hi=0.55, want=2, slack=3):
    """Dónde cortar. Tienen que caber dentro `want` huecos sustantivos, o los que quepan. De los
    cortes que dejan pocas referencias colgando (las mínimas más `slack`), el más corto.

    Se corta antes de un encabezado. Si ninguno sirve, antes de un párrafo.
    """
    n = len(full)
    heads = plant.find_headings(full)

    def feasible(cands):
        cands = [c for c in cands if lo * n <= c <= hi * n]
        if not cands or not gaps:
            return cands
        most = max(len(_inside(gaps, c)) for c in cands)
        return [c for c in cands if len(_inside(gaps, c)) >= min(want, most)] if most else []

    cands = feasible(cut_candidates(full))
    if not cands:
        cands = feasible(sorted({m.end() for m in plant.re.finditer(r"\n[ \t]*\n", full)}))
    if not cands:
        return None
    least = min(dangling(full, c, heads) for c in cands)
    return min(c for c in cands if dangling(full, c, heads) <= least + slack)


def plant_one(doc, full, gaps, seed, kind="A"):
    """Devuelve None o un dict con las dos versiones y la clave común."""
    cut = pick_cut(full, gaps)
    if cut is None:
        return None
    short = full[:cut]
    inside = _inside(gaps, cut)
    if gaps and not inside:
        return None
    c = plant.census(short)
    low = full.lower()
    c["term"] = [t for t in c["term"] if plant._absent(low, t["new"])]
    arts = [a for a, _ in plant.find_headings(full)]
    max_any = max([int(m.group(1)) for m in plant._ANY_SUB.finditer(full)] + arts + [0])
    for x in c["xref"]:
        x["max_art"] = max_any
    slots = plant.choose_slots(short, random.Random("%s|%s" % (seed, doc)), inside or None, c,
                               fill=True, min_plant=3)
    if not slots or (gaps and not any(s["family"] == "sub" for s in slots)):
        return None
    levels = plant.assign_levels(slots, kind)
    vshort, recs = plant.build_variant(short, slots, levels, random.Random("%s|%s|%s" % (seed, doc, kind)),
                                       universe=full)
    vlong = vshort + full[cut:]
    nlong = normalize(vlong)
    for r in recs:                       # la misma firma en las dos versiones, o ninguna
        if r["signature"] and nlong.count(r["signature"]) != 1:
            r["signature"] = None
    key = {}
    for arm, text in (("entero", vlong), ("recortado", vshort)):
        key[arm] = [dict(r, pos_frac=round(r["span"][0] / max(1, len(text)), 3)) for r in recs]
    return {"vid": plant.vid(seed, doc, kind + "|dentro"), "doc": doc, "kind": kind,
            "entero": vlong, "recortado": vshort, "key": key,
            "info": {"doc": doc, "cut": cut, "chars_entero": len(vlong), "chars_recortado": len(vshort),
                     "dangling": dangling(full, cut), "sub": sum(r["family"] == "sub" and r["planted"] for r in recs),
                     "planted": sum(r["planted"] for r in recs)}}


def plant_within(docs_dir, library, seed, only=(), exclude=(), n_docs=None):
    docs = plant.load_docs(docs_dir)
    out = []
    for name in sorted(docs):
        if only and not any(name.startswith(x) for x in only):
            continue
        if any(name.startswith(x) for x in exclude):
            continue
        gaps = None
        if library is not None:
            entry = library.get(name) or {}
            gaps = entry.get("gaps") if entry.get("sha") == plant.hashlib.sha1(
                docs[name].encode("utf-8")).hexdigest()[:12] else None
            if not gaps:
                continue
        one = plant_one(name, docs[name], gaps, seed)
        if one:
            out.append(one)
        if n_docs and len(out) >= n_docs:
            break
    return out


# ------------------------------------------------------------------------------ análisis

def reach(works):
    """Por revisión, hasta qué fracción del texto llega la última cita localizada."""
    import json
    import os
    from .score import MAX_FINDINGS, load_findings
    from .seal import unseal
    from .textutil import locate_quote, normalize_with_map
    out = []
    for work in works:
        with open(os.path.join(work, "manifest.json"), encoding="utf-8") as fh:
            m = json.load(fh)
        key = unseal(os.path.join(work, "sealed", "key.bin"))["variants"]
        for vid, info in key.items():
            with open(os.path.join(work, "variants", vid + ".txt"), encoding="utf-8") as fh:
                vtext = fh.read()
            vnorm, vidx = normalize_with_map(vtext)
            last = max(s["span"][0] for s in info["slots"] if s["planted"]) / len(vtext)
            for agent in m["reviewers"]:
                fs, status = load_findings(os.path.join(work, "reviews", agent, vid + ".json"),
                                           m.get("max_findings", MAX_FINDINGS))
                if status != "ok":
                    continue
                ends = [sp[1] for f in fs for sp in locate_quote(vnorm, vidx, f["quote"])[0]]
                out.append({"model": pool._model(agent), "vid": vid, "doc": info["doc"],
                            "reach": max(ends) / len(vtext) if ends else 0.0, "last_slot": last})
    return out


def _boot(per_doc, n=4000, seed=0):
    """IC 95 % de la diferencia de tasas (recortado menos entero) remuestreando contratos."""
    docs = sorted(per_doc)
    if len(docs) < 2:
        return None
    rng = random.Random(seed)
    diffs = []
    for _ in range(n):
        ke = ne = kr = nr = 0
        for _ in docs:
            d = per_doc[rng.choice(docs)]
            ke += d[0]; ne += d[1]; kr += d[2]; nr += d[3]
        if ne and nr:
            diffs.append(kr / nr - ke / ne)
    diffs.sort()
    return diffs[int(0.025 * len(diffs))], diffs[int(0.975 * len(diffs)) - 1]


def report(longs, shorts, audit_dropped=(), info=None):
    obs = {"entero": pool.load(longs, audit_dropped)[0], "recortado": pool.load(shorts, audit_dropped)[0]}
    cells = {arm: defaultdict(list) for arm in ARMS}
    for arm in ARMS:
        for o in obs[arm]:
            cells[arm][(o["vid"], o["slot"], pool._model(o["agent"]))].append(o)
    keys = sorted(set(cells["entero"]) & set(cells["recortado"]))
    models = [m for m in pool.MODELS if any(k[2] == m for k in keys)]
    first = {k: cells["entero"][k][0] for k in keys}
    docs = sorted({first[k]["doc"] for k in keys})
    passes = {arm: max((len(cells[arm][k]) for k in keys), default=0) for arm in ARMS}
    L = ["# Dentro del contrato: entero frente a recortado", "",
         "%d contratos. Cada defecto es el mismo y está en el mismo sitio en las dos versiones; la "
         "recortada acaba en un encabezado poco después. %d pasadas del entero y %d del recortado "
         "por modelo." % (len(docs), passes["entero"], passes["recortado"]), ""]
    if info:
        L += ["| Contrato | Entero | Recortado | Plantados | Sustantivos | Referencias que quedan colgando |",
              "|---|---|---|---|---|---|"]
        for i in sorted(info, key=lambda i: i["doc"]):
            L.append("| `%s` | %s | %s | %d | %d | %d |" % (
                i["doc"][:28], "{:,}".format(i["chars_entero"]).replace(",", "."),
                "{:,}".format(i["chars_recortado"]).replace(",", "."), i["planted"], i["sub"], i["dangling"]))
        L.append("")

    def rate(arm, sel):
        fl = [o["flagged"] for k in sel for o in cells[arm][k]]
        return sum(fl), len(fl)

    def table(title, pred, ci=True):
        L.extend(["## " + title, "", "| Modelo | Entero | Recortado | Diferencia" + (" | IC 95 % por contrato |" if ci else " |"),
                  "|---|---|---|---|" + ("---|" if ci else "")])
        for m in models + ["los tres"]:
            sel = [k for k in keys if (m == "los tres" or k[2] == m) and pred(first[k])]
            if not sel:
                continue
            ke, ne = rate("entero", sel)
            kr, nr = rate("recortado", sel)
            row = "| %s | %d %% (%s) | %d %% (%s) | %+d puntos |" % (
                m, round(100 * ke / ne), pool._fmt(ke, ne), round(100 * kr / nr), pool._fmt(kr, nr),
                round(100 * (kr / nr - ke / ne)))
            if ci:
                per = {}
                for d in docs:
                    sd = [k for k in sel if first[k]["doc"] == d]
                    if sd:
                        per[d] = rate("entero", sd) + rate("recortado", sd)
                b = _boot(per)
                row += " %s |" % ("de %+d a %+d" % (round(100 * b[0]), round(100 * b[1])) if b else "n/d")
            L.append(row)
        L.append("")

    table("Defectos plantados", lambda o: o["planted"])
    table("Solo sustantivos", lambda o: o["planted"] and o["family"] == "sub")
    table("Solo formales", lambda o: o["planted"] and o["family"] != "sub")
    table("Controles sin editar (falsas alarmas)", lambda o: not o["planted"], ci=False)

    L += ["## Defecto a defecto", "",
          "Cada celda es un defecto plantado visto por un modelo, con todas sus pasadas.", "",
          "| Modelo | Celdas | Mejor en el recortado | Igual | Mejor en el entero | Siempre en el recortado y "
          "nunca en el entero | Al revés |", "|---|---|---|---|---|---|---|"]
    for m in models:
        sel = [k for k in keys if k[2] == m and first[k]["planted"]]
        up = same = down = only_s = only_l = 0
        for k in sel:
            e = [o["flagged"] for o in cells["entero"][k]]
            r = [o["flagged"] for o in cells["recortado"][k]]
            de, dr = sum(e) / len(e), sum(r) / len(r)
            up += dr > de
            down += dr < de
            same += dr == de
            only_s += all(r) and not any(e)
            only_l += all(e) and not any(r)
        L.append("| %s | %d | %d | %d | %d | %d | %d |" % (m, len(sel), up, same, down, only_s, only_l))
    L.append("")

    L += ["## Por contrato, defectos plantados", "",
          "| Contrato | " + " | ".join("%s entero | %s recortado" % (m, m) for m in models) + " |",
          "|---|" + "---|---|" * len(models)]
    for d in docs:
        row = []
        for m in models:
            sel = [k for k in keys if k[2] == m and first[k]["doc"] == d and first[k]["planted"]]
            row += [pool._fmt(*rate("entero", sel)), pool._fmt(*rate("recortado", sel))]
        L.append("| `%s` | %s |" % (d[:28], " | ".join(row)))
    L.append("")

    rl = reach(longs)
    if rl:
        L += ["## Hasta dónde llegan las citas en el contrato entero", "",
              "Fracción del texto en la que cae la última cita de cada revisión. Es una pista y no una "
              "medida de lectura: quien no cita nada del final puede haberlo leído sin encontrar nada.", "",
              "| Modelo | Revisiones | Alcance mediano | No pasan del 60 % del texto | Su última cita queda "
              "antes del último defecto plantado |", "|---|---|---|---|---|"]
        for m in models:
            sel = sorted(r["reach"] for r in rl if r["model"] == m)
            if sel:
                L.append("| %s | %d | %d %% | %d | %d |" % (
                    m, len(sel), round(100 * sel[len(sel) // 2]), sum(x < 0.6 for x in sel),
                    sum(r["reach"] < r["last_slot"] for r in rl if r["model"] == m)))
        L.append("")
        short_docs = sorted({r["doc"] for r in rl if r["reach"] < 0.6})
        if short_docs:
            L += ["Contratos con alguna revisión que no pasa del 60 %: " +
                  ", ".join("`%s` (%d de %d)" % (d[:24], sum(r["reach"] < 0.6 for r in rl if r["doc"] == d),
                                                 sum(r["doc"] == d for r in rl)) for d in short_docs) + ".", ""]

    L += ["## Cuánto escriben", "", "| Modelo | Hallazgos por revisión, entero | Recortado | "
          "Fuera de los huecos, entero | Recortado |", "|---|---|---|---|---|"]
    for m in models:
        vals = {}
        for arm in ARMS:
            seen = {}
            for o in obs[arm]:
                if pool._model(o["agent"]) == m:
                    seen[(o["run"], o["vid"])] = (o["nf"], o["extra"])
            vals[arm] = seen
        if vals["entero"] and vals["recortado"]:
            avg = lambda arm, i: sum(v[i] for v in vals[arm].values()) / len(vals[arm])
            L.append("| %s | %.1f | %.1f | %.1f | %.1f |" % (
                m, avg("entero", 0), avg("recortado", 0), avg("entero", 1), avg("recortado", 1)))
    L.append("")
    return "\n".join(L) + "\n"
