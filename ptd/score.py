"""Puntuación sin juez: empareja hallazgos de un revisor con los huecos plantados.

Un hueco cuenta como señalado si (a) la cita de algún hallazgo se localiza en el documento
y solapa el hueco (con un margen), o (b) el hallazgo menciona la firma única del defecto
(por ejemplo "section 27.4"). Los huecos sin editar (fantasmas) miden la tasa base de
falsas alarmas con exactamente la misma regla.

Los sustantivos tienen dos mitades. Un revisor puede citar con toda razón el pasaje que no se
tocó (el ancla) y decir que choca con el otro. Eso cuenta como (c): la cita solapa el ancla y
el hallazgo nombra el valor plantado. Sin esa segunda condición, cualquier hallazgo que pasara
por el ancla se apuntaría el acierto.
"""
import json
import os
import re

from .textutil import locate_quote, normalize, normalize_with_map, overlaps

MAX_FINDINGS = 12
PAD = 40


def _extract_json(raw):
    raw = raw.strip()
    try:
        return json.loads(raw)
    except Exception:
        pass
    raw2 = re.sub(r"^```(?:json)?\s*|\s*```$", "", raw, flags=re.S).strip()
    try:
        return json.loads(raw2)
    except Exception:
        pass
    i, depth, start = 0, 0, None
    in_str = esc = False
    for i, ch in enumerate(raw):
        if in_str:
            if esc:
                esc = False
            elif ch == "\\":
                esc = True
            elif ch == '"':
                in_str = False
            continue
        if ch == '"':
            in_str = True
        elif ch == "{":
            if depth == 0:
                start = i
            depth += 1
        elif ch == "}":
            depth -= 1
            if depth == 0 and start is not None:
                try:
                    return json.loads(raw[start:i + 1])
                except Exception:
                    start = None
    raise ValueError("JSON no interpretable")


def _s(x):
    return x if isinstance(x, str) else ("" if x is None else str(x))


def load_findings(path, cap=MAX_FINDINGS):
    """Devuelve (hallazgos, estado). Estado: ok | falta | invalido. Lo que pase del tope no cuenta."""
    if not os.path.exists(path):
        return [], "falta"
    try:
        with open(path, encoding="utf-8") as fh:
            obj = _extract_json(fh.read())
        raw = obj.get("findings") if isinstance(obj, dict) else obj
        if not isinstance(raw, list):
            return [], "invalido"
        out = []
        for f in raw[:cap]:
            if isinstance(f, dict):
                out.append({"quote": _s(f.get("quote")), "section": _s(f.get("section")),
                            "issue": _s(f.get("issue")), "severity": _s(f.get("severity"))})
        return out, "ok"
    except Exception:
        return [], "invalido"


def _sig_ok(sig):
    return bool(sig) and len(sig) >= 8 and (" " in sig or any(c.isdigit() for c in sig))


def _names_value(blob, new):
    """¿Nombra el hallazgo el valor plantado? Vale la forma completa, las letras o la cifra."""
    full = normalize(new)
    forms = [full]
    if "(" in full:
        forms.append(full.split("(")[0].strip())
        digits = re.search(r"\d[\d,]*(?:\.\d+)?", full)
        if digits:
            forms.append(digits.group())
    return any(re.search(r"(?<![a-z0-9.,$-])(?<!section )(?<!article )" + re.escape(f)
                         + r"(?![a-z0-9-])(?![.,]\d)", blob) for f in forms if f)


def match(vtext, slots, findings, pad=PAD):
    """Para cada hueco, índices de los hallazgos que lo señalan. También estadísticas de citas."""
    vnorm, vidx = normalize_with_map(vtext)
    located, stats = [], {}
    for f in findings:
        spans, st = locate_quote(vnorm, vidx, f["quote"])
        located.append(spans)
        stats[st] = stats.get(st, 0) + 1
    blobs = [normalize(" ".join((f["quote"], f["issue"], f["section"]))) for f in findings]
    hits = {}
    for s in slots:
        idx = []
        for i in range(len(findings)):
            ok = any(overlaps(sp, s["span"], pad) for sp in located[i])
            if not ok and s["planted"] and _sig_ok(s.get("signature")):
                ok = s["signature"] in blobs[i]
            if not ok and s["planted"] and s.get("anchor"):
                ok = (any(overlaps(sp, s["anchor"]) for sp in located[i])
                      and _names_value(blobs[i], s["new"]))
            if ok:
                idx.append(i)
        hits[s["slot"]] = idx
    return hits, stats


def score_run(work, key, reviewers, cap=MAX_FINDINGS):
    """Puntúa todas las revisiones presentes. Devuelve la estructura de resultados."""
    out = {"reviews": {}}
    for agent in reviewers:
        out["reviews"][agent] = {}
        for vid, info in sorted(key.items()):
            path = os.path.join(work, "reviews", agent, vid + ".json")
            findings, status = load_findings(path, cap)
            rec = {"status": status, "n_findings": len(findings)}
            if status == "ok":
                with open(os.path.join(work, "variants", vid + ".txt"), encoding="utf-8") as fh:
                    vtext = fh.read()
                hits, stats = match(vtext, info["slots"], findings)
                matched = set(i for v in hits.values() for i in v)
                rec.update({"hits": hits, "quotes": stats,
                            "unmatched": len(findings) - len(matched)})
            out["reviews"][agent][vid] = rec
    return out


def observations(key, results):
    """Aplana a observaciones (una por revisor, variante y hueco)."""
    obs = []
    for agent, per in results["reviews"].items():
        for vid, rec in per.items():
            if rec["status"] != "ok":
                continue
            info = key[vid]
            for s in info["slots"]:
                obs.append({"agent": agent, "vid": vid, "doc": info["doc"], "variant": info["kind"],
                            "slot": s["slot"], "family": s["family"], "kind": s["kind"],
                            "tier": s["tier"], "planted": s["planted"],
                            "flagged": bool(rec["hits"].get(s["slot"]))})
    return obs
