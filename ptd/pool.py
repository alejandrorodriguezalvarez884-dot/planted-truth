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

from .score import MAX_FINDINGS, load_findings, match, observations
from .seal import unseal
from .textutil import locate_quote, normalize, normalize_with_map, overlaps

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
            rec = results["reviews"][o["agent"]][o["vid"]]
            o = dict(o, run=m["run_id"], chars=chars[o["vid"]], pos=pos[(o["vid"], o["slot"])],
                     nf=rec["n_findings"], extra=rec["unmatched"])
            obs.append(o)
            docs[o["doc"]] = {"chars": o["chars"], "arm": arm_of(o["chars"]), "run": m["run_id"]}
    return obs, docs, dropped, n_audit


MODELS = ["haiku", "sonnet", "opus"]


def _model(agent):
    return agent.rsplit("-", 1)[-1]


def _model_rank(agent):
    m = _model(agent)
    return (MODELS.index(m) if m in MODELS else len(MODELS), agent)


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
    agents = sorted({o["agent"] for o in obs}, key=_model_rank)
    short = [_model(a) for a in agents]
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
    # el tope: si la revisión ya lleva 12 hallazgos, un defecto plantado puede quedarse fuera
    # no porque no se viera sino porque no cabía
    from .score import MAX_FINDINGS
    L += ["## 6. El tope de %d hallazgos" % MAX_FINDINGS, "",
          "Una revisión que llega al tope pudo ver un defecto y dejarlo fuera por falta de sitio.", "",
          "| Revisor | Revisiones en el tope | Detección en el tope | Detección por debajo | "
          "Hallazgos fuera de los huecos, media |", "|---|---|---|---|---|"]
    for a, sh in zip(agents, short):
        revs = {}
        for o in obs:
            if o["agent"] == a:
                revs[(o["run"], o["vid"])] = (o["nf"], o["extra"])
        at = {k for k, (nf, _) in revs.items() if nf >= MAX_FINDINGS}
        sel = [o for o in planted if o["agent"] == a]
        L.append("| %s | %d/%d | %s | %s | %.1f |" % (
            sh, len(at), len(revs), _fmt(*_rate([o for o in sel if (o["run"], o["vid"]) in at])),
            _fmt(*_rate([o for o in sel if (o["run"], o["vid"]) not in at])),
            sum(e for _, e in revs.values()) / max(1, len(revs))))
    L.append("")
    L += ["Por contrato, hallazgos por revisión (media de los %d revisores) y sustantivos cazados:" % len(agents), "",
          "| Contrato | Hallazgos | Fuera de los huecos | Sustantivos |", "|---|---|---|---|"]
    for doc, info in sorted(docs.items(), key=lambda kv: kv[1]["chars"]):
        revs = {}
        for o in obs:
            if o["doc"] == doc:
                revs[(o["agent"], o["vid"])] = (o["nf"], o["extra"])
        L.append("| `%s` | %.1f | %.1f | %s |" % (
            doc[:28], sum(n for n, _ in revs.values()) / len(revs), sum(e for _, e in revs.values()) / len(revs),
            _fmt(*_rate([o for o in planted if o["doc"] == doc and o["family"] == "sub"]))))
    L.append("")

    fa = [o for o in obs if not o["planted"]]
    L += ["Falsas alarmas en controles: %s." % ", ".join(
        "%s %s" % (s, _fmt(*_rate([o for o in fa if o["agent"] == a]))) for a, s in zip(agents, short)), ""]
    return "\n".join(L) + "\n"


def compare(base, other, audit_dropped=()):
    """Las mismas variantes y los mismos huecos revisados con dos instrumentos, emparejados."""
    b_obs = load(base, audit_dropped)[0]
    o_obs = load(other, audit_dropped)[0]
    vids = {o["vid"] for o in o_obs}
    bk = {(o["vid"], o["slot"], _model(o["agent"])): o for o in b_obs if o["vid"] in vids}
    ok = {(o["vid"], o["slot"], _model(o["agent"])): o for o in o_obs}
    keys = sorted(set(bk) & set(ok))
    models = [m for m in MODELS if any(k[2] == m for k in keys)]
    docs = sorted({bk[k]["doc"] for k in keys})
    L = ["# Mismas variantes, dos instrumentos", "",
         "%d variantes de %d contratos. Cada defecto plantado se compara consigo mismo: misma "
         "variante, mismo hueco, mismo modelo. Solo cambia el instrumento de revisión." % (
             len({k[0] for k in keys}), len(docs)), ""]

    def table(title, pred):
        L.extend(["## " + title, "", "| Modelo | Original | Repetida | Solo en la original | Solo en la repetida |",
                  "|---|---|---|---|---|"])
        for m in models:
            sel = [k for k in keys if k[2] == m and pred(bk[k])]
            b = sum(bk[k]["flagged"] for k in sel)
            o = sum(ok[k]["flagged"] for k in sel)
            lost = sum(bk[k]["flagged"] and not ok[k]["flagged"] for k in sel)
            won = sum(ok[k]["flagged"] and not bk[k]["flagged"] for k in sel)
            L.append("| %s | %s | %s | %d | %d |" % (m, _fmt(b, len(sel)), _fmt(o, len(sel)), lost, won))
        L.append("")

    table("Defectos plantados", lambda o: o["planted"])
    table("Solo sustantivos", lambda o: o["planted"] and o["family"] == "sub")
    table("Solo formales", lambda o: o["planted"] and o["family"] != "sub")
    table("Controles sin editar (falsas alarmas)", lambda o: not o["planted"])

    L += ["## Por contrato, defectos plantados", "",
          "| Contrato | " + " | ".join("%s orig. | %s rep." % (m, m) for m in models) + " |",
          "|---|" + "---|---|" * len(models)]
    for d in docs:
        cells = []
        for m in models:
            sel = [k for k in keys if k[2] == m and bk[k]["doc"] == d and bk[k]["planted"]]
            cells += [_fmt(sum(bk[k]["flagged"] for k in sel), len(sel)),
                      _fmt(sum(ok[k]["flagged"] for k in sel), len(sel))]
        L.append("| `%s` | %s |" % (d[:28], " | ".join(cells)))
    L.append("")

    L += ["## Cuánto escriben", "", "| Modelo | Hallazgos por revisión, original | Repetida | Fuera de los huecos, original | Repetida |",
          "|---|---|---|---|---|"]
    for m in models:
        rb = {(o["vid"]): (o["nf"], o["extra"]) for o in b_obs if o["vid"] in vids and _model(o["agent"]) == m}
        ro = {(o["vid"]): (o["nf"], o["extra"]) for o in o_obs if _model(o["agent"]) == m}
        common = sorted(set(rb) & set(ro))
        if common:
            avg = lambda r, i: sum(r[v][i] for v in common) / len(common)
            L.append("| %s | %.1f | %.1f | %.1f | %.1f |" % (m, avg(rb, 0), avg(ro, 0), avg(rb, 1), avg(ro, 1)))
    L.append("")
    return "\n".join(L) + "\n"


def union_cost(works, keep):
    """Qué hay que leer al juntar pasadas: hallazgos por pasada y hallazgos distintos en la unión.

    `keep` son las celdas (variante, modelo) con dos pasadas o más. Dos hallazgos son el mismo
    si sus citas se pisan en el texto o, cuando no se localizan, si la cita es idéntica.
    """
    per = defaultdict(list)                       # (vid, modelo) -> una lista de hallazgos por pasada
    for work in works:
        with open(os.path.join(work, "manifest.json"), encoding="utf-8") as fh:
            m = json.load(fh)
        key = unseal(os.path.join(work, "sealed", "key.bin"))["variants"]
        for agent in m["reviewers"]:
            for vid, info in key.items():
                if (vid, _model(agent)) not in keep:
                    continue
                fs, status = load_findings(os.path.join(work, "reviews", agent, vid + ".json"),
                                           m.get("max_findings", MAX_FINDINGS))
                if status != "ok":
                    continue
                with open(os.path.join(work, "variants", vid + ".txt"), encoding="utf-8") as fh:
                    vtext = fh.read()
                vnorm, vidx = normalize_with_map(vtext)
                hits = match(vtext, [x for x in info["slots"] if x["planted"]], fs)[0]
                good = {i for v in hits.values() for i in v}
                per[(vid, _model(agent))].append([
                    {"spans": locate_quote(vnorm, vidx, f["quote"])[0], "quote": normalize(f["quote"]),
                     "hit": i in good} for i, f in enumerate(fs)])
    out = {}
    for (vid, model), passes in per.items():
        flat = [f for p in passes for f in p]
        parent = list(range(len(flat)))

        def find(i):
            while parent[i] != i:
                parent[i] = parent[parent[i]]
                i = parent[i]
            return i

        for i in range(len(flat)):
            for j in range(i):
                a, b = flat[i], flat[j]
                same = any(overlaps(x, y) for x in a["spans"] for y in b["spans"]) or (
                    not a["spans"] and not b["spans"] and a["quote"] and a["quote"] == b["quote"])
                if same:
                    parent[find(i)] = find(j)
        groups = defaultdict(list)
        for i, f in enumerate(flat):
            groups[find(i)].append(f)
        o = out.setdefault(model, {"reviews": 0, "variants": 0, "found": 0, "other": 0,
                                   "u_all": 0, "u_other": 0})
        o["reviews"] += len(passes)
        o["variants"] += 1
        o["found"] += len(flat)
        o["other"] += sum(not f["hit"] for f in flat)
        o["u_all"] += len(groups)
        o["u_other"] += sum(not any(f["hit"] for f in g) for g in groups.values())
    return out


def reliability(works, audit_dropped=()):
    """Varias pasadas del mismo instrumento sobre las mismas variantes: cuánto cambia el resultado."""
    obs = load(works, audit_dropped)[0]
    cells = defaultdict(list)
    for o in obs:
        cells[(o["vid"], o["slot"], _model(o["agent"]))].append(o)
    cells = {k: v for k, v in cells.items() if len(v) >= 2}
    n_pass = max(len(v) for v in cells.values()) if cells else 0
    models = [m for m in MODELS if any(k[2] == m for k in cells)]
    L = ["# Fiabilidad entre pasadas", "",
         "%d variantes, hasta %d pasadas de cada una con el mismo revisor y el mismo tope. Una celda "
         "es un defecto plantado visto por un modelo." % (len({k[0] for k in cells}), n_pass), ""]

    def block(title, pred):
        L.extend(["## " + title, "",
                  "| Modelo | Celdas | Siempre cazado | Nunca cazado | A veces | Detección media | "
                  "Pasada a pasada |", "|---|---|---|---|---|---|---|"])
        for m in models:
            sel = {k: v for k, v in cells.items() if k[2] == m and pred(v[0])}
            if not sel:
                continue
            always = sum(all(o["flagged"] for o in v) for v in sel.values())
            never = sum(not any(o["flagged"] for o in v) for v in sel.values())
            tot = sum(len(v) for v in sel.values())
            hit = sum(o["flagged"] for v in sel.values() for o in v)
            # la pasada es el orden en que se dieron las tandas: la k-ésima que contiene la variante
            per_pass = defaultdict(lambda: [0, 0])
            for v in sel.values():
                for i, o in enumerate(v):
                    per_pass[i][0] += o["flagged"]
                    per_pass[i][1] += 1
            L.append("| %s | %d | %d | %d | %d | %d %% (%s) | %s |" % (
                m, len(sel), always, never, len(sel) - always - never, round(100 * hit / tot), _fmt(hit, tot),
                ", ".join(_fmt(*per_pass[i]) for i in sorted(per_pass))))
        L.append("")

    block("Defectos plantados", lambda o: o["planted"])
    block("Solo sustantivos", lambda o: o["planted"] and o["family"] == "sub")
    block("Solo formales", lambda o: o["planted"] and o["family"] != "sub")
    block("Controles sin editar", lambda o: not o["planted"])

    # ¿se parecen más dos pasadas del mismo modelo que dos modelos distintos?
    planted = defaultdict(dict)
    for (vid, slot, m), v in cells.items():
        if v[0]["planted"]:
            planted[(vid, slot)][m] = [o["flagged"] for o in v]

    def agree(pairs):
        same = tot = 0
        for a, b in pairs:
            same += a == b
            tot += 1
        return "%d %% (%s)" % (round(100 * same / tot), _fmt(same, tot)) if tot else "n/d"

    L += ["## Mismo modelo frente a modelo distinto", "",
          "Acuerdo celda a celda sobre los defectos plantados: cuántas veces dos lecturas del mismo "
          "defecto dan el mismo resultado.", "",
          "| Comparación | Acuerdo |", "|---|---|"]
    for m in models:
        L.append("| %s con %s, dos pasadas distintas | %s |" % (m, m, agree(
            (f[i], f[j]) for c in planted.values() for f in [c.get(m, [])]
            for i in range(len(f)) for j in range(i + 1, len(f)))))
    for i, a in enumerate(models):
        for b in models[i + 1:]:
            L.append("| %s con %s, misma pasada | %s |" % (a, b, agree(
                (x, y) for c in planted.values() if a in c and b in c for x, y in zip(c[a], c[b]))))
    every = [c for c in planted.values() if all(m in c for m in models)]
    none = sum(not any(any(c[m]) for m in models) for c in every)
    allways = sum(all(all(c[m]) for m in models) for c in every)
    some = sum(all(any(c[m]) for m in models) for c in every)
    L += ["", "De %d defectos plantados, %d los cazan los tres modelos en todas las pasadas, %d los caza "
          "cada modelo al menos una vez y %d no los caza ninguno en ninguna pasada." % (
              len(every), allways, some, none), ""]
    L.append("| Modelo | Una pasada, de media | Alguna de las pasadas |")
    L.append("|---|---|---|")
    for m in models:
        fl = [c[m] for c in planted.values() if m in c]
        L.append("| %s | %.1f/%d | %d/%d |" % (m, sum(sum(f) / len(f) for f in fl), len(fl),
                                              sum(any(f) for f in fl), len(fl)))
    L.append("")

    cost = union_cost(works, {(k[0], k[2]) for k in cells})
    L += ["## Lo que hay que leer al juntar pasadas", "",
          "Hallazgos por variante. \"Otros\" son los que no señalan ningún defecto plantado: pueden "
          "ser defectos reales del contrato original o falsos, aquí no se distingue.", "",
          "| Modelo | Una pasada: hallazgos | Una pasada: otros | Unión: hallazgos distintos | "
          "Unión: otros |", "|---|---|---|---|---|"]
    for m in models:
        c = cost.get(m)
        if c:
            L.append("| %s | %.1f | %.1f | %.1f | %.1f |" % (
                m, c["found"] / c["reviews"], c["other"] / c["reviews"],
                c["u_all"] / c["variants"], c["u_other"] / c["variants"]))
    L.append("")

    L += ["## Por contrato, defectos plantados: cazados en cada pasada", "",
          "| Contrato | " + " | ".join(models) + " |", "|---|" + "---|" * len(models)]
    docs = sorted({v[0]["doc"] for v in cells.values()})
    runs = sorted({o["run"] for v in cells.values() for o in v})
    for d in docs:
        row = []
        for m in models:
            per = []
            for r in runs:
                sel = [o for k, v in cells.items() if k[2] == m for o in v
                       if o["run"] == r and o["doc"] == d and o["planted"]]
                if sel:
                    per.append(_fmt(*_rate(sel)))
            row.append(", ".join(per))
        L.append("| `%s` | %s |" % (d[:28], " | ".join(row)))
    L.append("")
    return "\n".join(L) + "\n"
