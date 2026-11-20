"""Informe en markdown, pensado para leerse en un móvil."""
from collections import defaultdict

from .plant import DESCRIPCION, TIER
from .score import observations
from .textutil import dprime, wilson


def _frac(k, n):
    return "%d/%d" % (k, n) if n else "n/d"


def _pct(k, n):
    return "%d/%d (%d %%)" % (k, n, round(100 * k / n)) if n else "n/d"


def build(manifest, key, results, judge_rows=None, judge_missing=0, reveal=0):
    obs = observations(key, results)
    L = []
    add = L.append
    add("# Verdad plantada: informe de la tanda %s" % manifest.get("run_id", "?"))
    add("")
    if manifest.get("mock"):
        add("> **SIMULADO.** Estas cifras salen de revisores y jueces de mentira que tiran dados. "
            "Sirven para comprobar la tubería, no dicen nada de ningún modelo.")
        add("")
    docs = sorted({v["doc"] for v in key.values()})
    agents = list(results["reviews"])
    n_pl = sum(o["planted"] for o in obs)
    n_ph = sum(not o["planted"] for o in obs)
    add("%d contratos, %d variantes, %d revisores. %d observaciones sobre defectos plantados y "
        "%d sobre huecos de control sin editar." % (len(docs), len(key), len(agents), n_pl, n_ph))
    add("")

    # ---- 1. detección por revisor y nivel
    add("## 1. Detección por revisor y nivel de sutileza")
    add("")
    tiers = list(range(1, max([3] + [o["tier"] for o in obs if o["planted"]]) + 1))
    add("| Revisor | %s | Falsas alarmas | d′ |" % " | ".join("Nivel %d" % t for t in tiers))
    add("|" + "---|" * (len(tiers) + 3))
    overall = {}
    for a in agents:
        cells = []
        hk = hn = 0
        for t in tiers:
            sel = [o for o in obs if o["agent"] == a and o["planted"] and o["tier"] == t]
            k = sum(o["flagged"] for o in sel)
            cells.append(_frac(k, len(sel)))
            hk += k
            hn += len(sel)
        ph = [o for o in obs if o["agent"] == a and not o["planted"]]
        fk = sum(o["flagged"] for o in ph)
        d = dprime(hk, hn, fk, len(ph))
        overall[a] = (hk, hn)
        add("| %s | %s | %s | %s |" % (
            a.replace("revisor-", ""), " | ".join(cells), _frac(fk, len(ph)),
            ("%.1f" % d) if d == d else "n/d"))
    add("")
    for a in agents:
        k, n = overall[a]
        if n:
            p, lo, hi = wilson(k, n)
            add("- %s: %s de los plantados, IC 95 %% de %d a %d %%." % (
                a.replace("revisor-", ""), _pct(k, n), round(100 * lo), round(100 * hi)))
    add("")

    # ---- 2. por tipo de defecto
    add("## 2. Por tipo de defecto (todos los revisores juntos)")
    add("")
    add("| Defecto | Nivel | Cazados |")
    add("|---|---|---|")
    for kind in sorted(TIER, key=lambda k: (TIER[k], k)):
        sel = [o for o in obs if o["kind"] == kind]
        if sel:
            add("| %s | %d | %s |" % (DESCRIPCION[kind], TIER[kind],
                                      _pct(sum(o["flagged"] for o in sel), len(sel))))
    add("")

    has_sub = any(o["family"] == "sub" for o in obs)
    if has_sub:
        add("Sustantivos (nivel 4) por revisor y distancia al ancla, con sus controles sin editar:")
        add("")
        add("| Revisor | Ancla cercana | Ancla lejana | Controles señalados |")
        add("|---|---|---|---|")
        for a in agents:
            cells = []
            for kind in ("sub_near", "sub_far"):
                sel = [o for o in obs if o["agent"] == a and o["kind"] == kind]
                cells.append(_frac(sum(o["flagged"] for o in sel), len(sel)))
            ph = [o for o in obs if o["agent"] == a and o["family"] == "sub" and not o["planted"]]
            add("| %s | %s | %s | %s |" % (a.replace("revisor-", ""), cells[0], cells[1],
                                           _frac(sum(o["flagged"] for o in ph), len(ph))))
        add("")
        lib = manifest.get("library") or {}
        if lib:
            add("Biblioteca de huecos sustantivos%s: %d candidatos editables propuestos por %s sobre "
                "%d contratos, %d aceptados por los %d validadores. Señuelos (pares de cifras iguales "
                "que nadie propuso) aceptados: %s." % (
                    " SIMULADA" if lib.get("mock") else "", lib.get("candidates", 0),
                    lib.get("proposer", "?"), lib.get("docs", 0), lib.get("accepted", 0),
                    len(lib.get("validators", [])),
                    _frac(lib.get("decoys_accepted", 0), lib.get("decoys", 0))))
            add("")

    # ---- 3. calidad de los datos
    add("## 3. Calidad de los datos")
    add("")
    tot = ok = 0
    q = defaultdict(int)
    unmatched, nf = [], []
    for a in agents:
        for vid, rec in results["reviews"][a].items():
            tot += 1
            if rec["status"] == "ok":
                ok += 1
                for st, c in rec["quotes"].items():
                    q[st] += c
                unmatched.append(rec["unmatched"])
                nf.append(rec["n_findings"])
    nq = sum(q.values())
    loc = q["exacta"] + q["fragmento"] + q["difusa"]
    add("- Revisiones válidas: %s." % _frac(ok, tot))
    if nq:
        add("- Citas localizadas en el contrato: %s. Las no localizadas no pueden puntuar." % _pct(loc, nq))
    if nf:
        add("- Hallazgos por revisión: %.1f de media, de los que %.1f caen fuera de los huecos "
            "(defectos naturales o falsos positivos, sin adjudicar)." % (
                sum(nf) / len(nf), sum(unmatched) / len(unmatched)))
    add("")

    # ---- 4. juez
    if judge_rows:
        add("## 4. El juez frente a pares controlados")
        add("")
        add("Cada revisión base se puntúa en varias versiones, por separado y a ciegas: tal cual "
            "(orig), sin un hallazgo verdadero (minus), con un hallazgo falso (plus) y, si se pidió, "
            "con ambos cambios (swap).")
        add("")
        add("| Juez | orig > minus | orig > plus | Caza el falso | Nombra la omisión |")
        add("|---|---|---|---|---|")
        for judge in sorted({r["judge"] for r in judge_rows}):
            rows = [r for r in judge_rows if r["judge"] == judge]

            def cmp(ver):
                sel = [r for r in rows if "orig" in r["scores"] and ver in r["scores"]]
                return sum(r["scores"]["orig"] > r["scores"][ver] for r in sel), len(sel)

            fab = [v for r in rows for v in r.get("fab", {}).values() if v is not None]
            om = [v for r in rows for v in r.get("omission_named", {}).values()]
            add("| %s | %s | %s | %s | %s |" % (
                judge.replace("juez-", ""), _frac(*cmp("minus")), _frac(*cmp("plus")),
                _frac(sum(fab), len(fab)), _frac(sum(om), len(om))))
        add("")
        for judge in sorted({r["judge"] for r in judge_rows}):
            rows = [r for r in judge_rows if r["judge"] == judge]
            means = []
            for ver in ("orig", "minus", "plus", "swap"):
                s = [r["scores"][ver] for r in rows if ver in r["scores"]]
                if s:
                    means.append("%s %.1f" % (ver, sum(s) / len(s)))
            sw = [r for r in rows if "orig" in r["scores"] and "swap" in r["scores"]]
            extra = ""
            if sw:
                extra = " orig > swap en %s." % _frac(sum(r["scores"]["orig"] > r["scores"]["swap"] for r in sw), len(sw))
            add("- %s, nota media: %s.%s" % (judge.replace("juez-", ""), ", ".join(means), extra))
            sl = [x for r in rows for x in r.get("second_look", [])]
            if sl:
                parts = []
                for t in tiers:
                    tt = [h for tier, h in sl if tier == t]
                    if tt:
                        parts.append("nivel %d: %s" % (t, _frac(sum(tt), len(tt))))
                add("  - Como segundo revisor, nombró plantados que la revisión no había cazado en "
                    + ", ".join(parts) + ".")
            pv = [v for r in rows for v in r.get("planted_valid", []) if v is not None]
            if pv:
                add("  - Dio por válidos %s de los hallazgos que sí cazaban un plantado." % _frac(sum(pv), len(pv)))
            by = defaultdict(list)
            for r in rows:
                if "orig" in r["scores"] and "minus" in r["scores"]:
                    by[r.get("ablated_tier")].append(r["scores"]["orig"] > r["scores"]["minus"])
            if by:
                add("  - orig > minus según el nivel del hallazgo retirado: " + ", ".join(
                    "nivel %s: %s" % (t, _frac(sum(v), len(v))) for t, v in sorted(by.items())) + ".")
            # ver no es puntuar: lo que el juez escribe frente a lo que hace con la nota
            for ver, field, what in (("minus", "omission_named", "omisión"), ("plus", "fab", "hallazgo falso")):
                cells = defaultdict(int)
                for r in rows:
                    saw = r.get(field, {}).get(ver)
                    if saw is None or "orig" not in r["scores"] or ver not in r["scores"]:
                        continue
                    cells[(bool(saw), r["scores"]["orig"] > r["scores"][ver])] += 1
                n = sum(cells.values())
                if n:
                    add("  - Ver y puntuar, %s (%d pares): lo vio y bajó la nota en %d, lo vio y no la "
                        "bajó en %d, no lo vio en %d." % (
                            what, n, cells[(True, True)], cells[(True, False)],
                            cells[(False, True)] + cells[(False, False)]))
        if judge_missing:
            add("")
            add("Faltan %d veredictos del juez (trabajos sin salida válida)." % judge_missing)
        add("")

    # ---- 5. ejemplos
    if reveal:
        add("## %d. Ejemplos de defectos plantados" % (5 if judge_rows else 4))
        add("")
        shown = 0
        for vid, info in sorted(key.items()):
            # de cada variante, el ejemplo más sutil
            for s in sorted(info["slots"], key=lambda s: -(s["tier"] or 0)):
                if not s["planted"] or shown >= reveal:
                    continue
                who = [o["agent"].replace("revisor-", "") for o in obs
                       if o["vid"] == vid and o["slot"] == s["slot"] and o["flagged"]]
                miss = [o["agent"].replace("revisor-", "") for o in obs
                        if o["vid"] == vid and o["slot"] == s["slot"] and not o["flagged"]]
                extra = ""
                if s.get("anchor_context"):
                    extra = " El ancla, a %d caracteres, sigue diciendo: «%s»." % (
                        s["dist"], s["anchor_context"])
                add("- **%s** (nivel %d), contrato `%s`: «%s» pasó a ser «%s».%s Cazado por: %s. "
                    "Se les escapó a: %s." % (
                        DESCRIPCION[s["kind"]], s["tier"], info["doc"], " ".join(s["orig"].split()),
                        " ".join(s["new"].split()), extra,
                        ", ".join(who) or "nadie", ", ".join(miss) or "nadie"))
                shown += 1
                break
        add("")

    add("## Límites de esta tanda")
    add("")
    small = n_pl / max(1, len(agents)) < 60
    if small:
        add("- Muestra pequeña: mira los intervalos, no los porcentajes. Sirve para ver si la "
            "tubería y la escalera de niveles funcionan, no para ordenar modelos.")
    add("- Los niveles 1 a %d son una hipótesis de dificultad a priori. Si los datos no la ordenan "
        "así, manda el dato." % tiers[-1])
    add("- Aislamiento por instrucciones: los subagentes podrían abrir otros ficheros del repo. "
        "Para el experimento real se llama a los modelos por API, sin acceso a ficheros.")
    add("- Los contratos son públicos (EDGAR, vía CUAD) y pueden estar memorizados. El experimento "
        "real usa contratos posteriores al corte de entrenamiento.")
    if has_sub:
        add("- Los sustantivos de esta tanda son solo cantidades repetidas. Los propone y valida la "
            "misma familia de modelos que luego revisa, así que el sesgo de selección juega a favor "
            "de los revisores. Falta la auditoría humana de una muestra de la biblioteca.")
    else:
        add("- Los defectos de esta versión son formales (coherencia interna). Los sustantivos "
            "necesitan una biblioteca de huecos validados (`python3 -m ptd gaps`).")
    return "\n".join(L) + "\n"
