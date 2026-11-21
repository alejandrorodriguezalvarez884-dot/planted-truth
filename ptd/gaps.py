"""Huecos sustantivos: una cantidad que otro pasaje del contrato fija.

Las familias formales de `plant.py` dejan un rastro que se comprueba de forma mecánica (letras
frente a cifra, sección que no existe). Aquí el pasaje editado es coherente por sí solo:
"six (6) months" pasa a ser "seven (7) months", en letras y en cifra. El defecto solo existe
porque otro pasaje, el ancla, sigue diciendo seis.

Que dos pasajes hablen de la misma cantidad no se puede decidir con una expresión regular, así
que el hueco lo propone un modelo sobre el contrato original y lo confirman otros dos antes de
plantar nada. Los validadores ven el valor nuevo exacto, porque subir un plazo puede ser un
defecto y bajarlo no. Entre las propuestas se mezclan señuelos (pares de cifras iguales que
nadie propuso) para medir cuánto acepta cada validador sin mirar. La edición la hace este módulo, no
un modelo, para que no quede rastro de estilo.

La biblioteca resultante se guarda sellada fuera de `work/` y se reutiliza entre tandas.
"""
import hashlib
import json
import os
import random
import re

from .plant import find_wd
from .seal import seal, unseal
from .textutil import locate_quote, normalize_with_map, overlaps

PROPOSER = "proponente"
VALIDATORS = ["validador-sonnet", "validador-opus"]
AUDITOR = "auditor"     # un modelo que no ha sido proponente, validador ni revisor
AUDIT_VERDICTS = ("defect", "not_defect", "unsure")
MIN_DIST = 300          # caracteres mínimos entre la cifra editable y su ancla
MAX_DECOYS = 3
VERDICTS = ("linked", "independent", "unsure")

# ----------------------------------------------------------------------------- números

_UNITS = ("zero one two three four five six seven eight nine ten eleven twelve thirteen "
          "fourteen fifteen sixteen seventeen eighteen nineteen").split()
_TENS = "twenty thirty forty fifty sixty seventy eighty ninety".split()
_VAL = dict({w: i for i, w in enumerate(_UNITS)}, **{w: 10 * (i + 2) for i, w in enumerate(_TENS)})
_SCALES = {"thousand": 1000, "million": 1000000}
_NUMWORD = sorted(list(_VAL) + list(_SCALES) + ["hundred", "and"], key=len, reverse=True)
_LEAD = re.compile(r"(?:(?:%s)(?![A-Za-z])[\s-]*)+" % "|".join(_NUMWORD), re.I)
_DIGITS = re.compile(r"\d[\d,]*(?:\.\d+)?")
_TAIL = r"(?:percent|per\s+cent|(?:u\.?s\.?\s*)?dollars)"
_TAIL_OK = re.compile(r"^(?:%s)?$" % _TAIL, re.I)
_CUR = r"(?:u\.?s\.?\s*)?\$?"
_NUMSEQ = r"(?:(?:%s)(?![A-Za-z])[\s-]*)+" % "|".join(_NUMWORD)
# la misma cantidad escrita dos veces seguidas: "thirty (30)" o "30 (thirty)"
_WD_ANY = re.compile(r"(?<![A-Za-z])(%s)(?:%s\s*)?\(\s*%s\s*(\d[\d,]*(?:\.\d+)?)\s*%%?\s*\)"
                     % (_NUMSEQ, _TAIL, _CUR), re.I)
_DW_ANY = re.compile(r"(?<![\d.,])(\d[\d,]*(?:\.\d+)?)\s*%%?\s*\(\s*(%s)(?:%s\s*)?\)" % (_NUMSEQ, _TAIL), re.I)
_LEFT = re.compile(r"(?<![A-Za-z])(%s)(?:%s\s*)?\(\s*%s\s*$" % (_NUMSEQ, _TAIL, _CUR), re.I)
_RIGHT_CLOSE = re.compile(r"\s*%?\s*\)")
_RIGHT_PAREN = re.compile(r"\s*(?:%s\s*)?\(\s*%s\s*\d[\d,]*(?:\.\d+)?\s*%%?\s*\)" % (_TAIL, _CUR), re.I)
LADDER = [2, 3, 4, 5, 6, 7, 10, 12, 15, 18, 20, 24, 30, 45, 60, 90, 120, 180, 365]


def words_to_number(words):
    total = cur = 0
    seen = False
    for t in re.split(r"[\s-]+", words.strip().lower()):
        if t == "and" or t == "":
            continue
        if t in _VAL:
            cur += _VAL[t]
        elif t == "hundred":
            cur = (cur or 1) * 100
        elif t in _SCALES:
            total += (cur or 1) * _SCALES[t]
            cur = 0
        else:
            return None
        seen = True
    return total + cur if seen else None


def number_to_words(n, hyphen="-"):
    n = int(n)
    if n < 20:
        return _UNITS[n]
    if n < 100:
        t, u = divmod(n, 10)
        return _TENS[t - 2] + ((hyphen + _UNITS[u]) if u else "")
    if n < 1000:
        h, r = divmod(n, 100)
        return _UNITS[h] + " hundred" + ((" " + number_to_words(r, hyphen)) if r else "")
    for name, scale in (("million", 1000000), ("thousand", 1000)):
        if n >= scale:
            q, r = divmod(n, scale)
            return number_to_words(q, hyphen) + " " + name + (
                (" " + number_to_words(r, hyphen)) if r else "")


def _num(digits):
    x = float(digits.replace(",", ""))
    return int(x) if x == int(x) else x


def parse_value(s):
    """Interpreta una cantidad tal como está escrita. Devuelve None si no la entiende.

    Formas: "thirty (30)", "two percent (2%)", "nine thousand dollars ($9,000)", "$50,000",
    "10%", "30" y "five". El resultado lleva los tramos de `s` que hay que sustituir.
    """
    par = s.find("(")
    lead = _LEAD.match(s)
    w = None
    if lead:
        w_end = len(s[:lead.end()].rstrip(" \t\n-"))
        if words_to_number(s[:w_end]) is not None:
            w = (0, w_end)
    if par >= 0:
        if not s.rstrip().endswith(")") or w is None:
            return None
        if not _TAIL_OK.match(" ".join(s[w[1]:par].split())):
            return None
        ds = list(_DIGITS.finditer(s, par))
        if len(ds) != 1 or not re.match(r"^%s$" % _CUR, s[par + 1:ds[0].start()].strip(), re.I):
            return None
        if s[ds[0].end():].replace(" ", "") not in (")", "%)"):
            return None
        val = _num(ds[0].group())
        if words_to_number(s[w[0]:w[1]]) != val:
            return None
        return {"form": "wd", "value": val, "words": w, "digits": ds[0].span()}
    if w is not None and w[1] == len(s.rstrip()):
        return {"form": "words", "value": words_to_number(s[:w[1]]), "words": w, "digits": None}
    m = re.match(r"^%s\s?(\d[\d,]*(?:\.\d+)?)\s?%%?$" % _CUR, s.strip(), re.I)
    if m:
        off = len(s) - len(s.lstrip())
        return {"form": "digits", "value": _num(m.group(1)), "words": None,
                "digits": (off + m.start(1), off + m.end(1))}
    return None


def new_value(v):
    """Otra cantidad verosímil para el mismo sitio. None si la cantidad no se toca."""
    if v in (0, 1) or v < 0:
        return None
    if isinstance(v, float):
        return v * 3
    if v < LADDER[-1]:
        return next(x for x in LADDER if x > v)
    return v * 2


def _style_words(orig, n):
    hyphen = " " if re.search(r"(?i)(?:%s)\s+(?:%s)(?![a-z])" % ("|".join(_TENS), "|".join(_UNITS[1:10])),
                              orig) else "-"
    out = number_to_words(n, hyphen)
    letters = [c for c in orig if c.isalpha()]
    if letters and all(c.isupper() for c in letters):
        return out.upper()
    if orig[:1].isupper():
        toks = re.split(r"[\s-]+", orig.strip())
        if len(toks) > 1 and all(t[:1].isupper() for t in toks if t.lower() != "and"):
            return re.sub(r"[a-z]+", lambda m: m.group().capitalize(), out)
        return out[:1].upper() + out[1:]
    return out


def _style_digits(orig, n):
    dec = len(orig.split(".")[1]) if "." in orig else 0
    if dec == 0 and isinstance(n, float) and n != int(n):
        dec = 1
    fmt = "{:,.%df}" if "," in orig else "{:.%df}"
    return (fmt % dec).format(n)


def render(s, parsed, new):
    """La cantidad `s` con el valor nuevo, respetando cómo estaba escrita."""
    pieces, cursor = [], 0
    for span, fn in ((parsed["words"], _style_words), (parsed["digits"], _style_digits)):
        if span is None:
            continue
        pieces.append(s[cursor:span[0]])
        pieces.append(fn(s[span[0]:span[1]], new))
        cursor = span[1]
    pieces.append(s[cursor:])
    return "".join(pieces)


def edited(s):
    """Texto nuevo para la cantidad `s`, o None si no es editable sin dejar rastro."""
    p = parse_value(s)
    if p is None:
        return None
    if p["form"] == "words" and (p["value"] != int(p["value"]) or p["value"] > 999999):
        return None
    new = new_value(p["value"])
    if new is None:
        return None
    if p["words"] is not None and new != int(new):
        return None
    out = render(s, p, new)
    return out if out != s else None


def expand(text, a, b):
    """Si la cifra forma parte de una cantidad escrita en letras y en número, toma las dos.

    Un modelo puede señalar solo "$9,000" dentro de "nine thousand dollars ($9,000)". Editar
    esa mitad dejaría letras y cifra sin cuadrar, que es justo el rastro que esta familia no
    debe dejar.
    """
    left = _LEFT.search(text, max(0, a - 160), a)
    close = _RIGHT_CLOSE.match(text, b)
    if left and close:
        start = left.start(1)
        skip = re.match(r"(?:and[\s-]+)+", text[start:a], re.I)
        return (start + (skip.end() if skip else 0), close.end())
    right = _RIGHT_PAREN.match(text, b)
    if right and words_to_number(text[a:b]) is not None:
        return (a, right.end())
    return (a, b)


def has_tell(text):
    """¿Hay en `text` una cantidad cuyas letras y cifra no coinciden?"""
    for rx, wi, di in ((_WD_ANY, 1, 2), (_DW_ANY, 2, 1)):
        for m in rx.finditer(text):
            words = re.sub(r"(?i)^(?:and[\s-]+)+", "", m.group(wi))
            if words_to_number(words) != _num(m.group(di)):
                return True
    return False


def clean_edit(text, span, new, echo=None):
    """Motivo por el que la edición dejaría rastro junto al pasaje, o None si no lo deja."""
    a, b = span
    lo, hi = max(0, a - 200), min(len(text), b + 120)
    before, after = text[lo:hi], text[lo:a] + new + text[b:hi]
    if has_tell(after) and not has_tell(before):
        return "letras y cifra dejarían de coincidir"
    if echo:
        near = text[max(0, a - MIN_DIST):a] + " | " + text[b:b + MIN_DIST]
        if re.search(r"(?<![\d.,])" + re.escape(echo) + r"(?![\d]|[.,]\d)", near):
            return "la misma cifra aparece al lado"
    return None


# ----------------------------------------------------------------------- rutas y lectura

def _p(lib, *parts):
    return os.path.join(lib, *parts)


def _sha(text):
    return hashlib.sha1(text.encode("utf-8")).hexdigest()[:12]


def _gid(doc, a, b):
    return "G" + hashlib.sha1(("%s|%d|%d" % (doc, a, b)).encode()).hexdigest()[:7].upper()


def _load_json(path):
    from .score import _extract_json
    if not os.path.exists(path):
        return None
    try:
        with open(path, encoding="utf-8") as fh:
            return _extract_json(fh.read())
    except Exception:
        return None


def load_proposals(path):
    """Devuelve (pares, estado). Estado: ok | falta | invalido."""
    if not os.path.exists(path):
        return [], "falta"
    obj = _load_json(path)
    raw = obj.get("pairs") if isinstance(obj, dict) else obj
    if not isinstance(raw, list):
        return [], "invalido"
    out = []
    for p in raw:
        if isinstance(p, dict):
            out.append({k: (p.get(k) if isinstance(p.get(k), str) else "")
                        for k in ("quote", "value", "anchor", "what")})
    return out, "ok"


def load_verdicts(path, ids):
    """Devuelve {id: veredicto} o None si falta, es inválido o no cubre todos los ids."""
    obj = _load_json(path)
    raw = obj.get("items") if isinstance(obj, dict) else obj
    if not isinstance(raw, list):
        return None
    out = {}
    for it in raw:
        if isinstance(it, dict) and isinstance(it.get("id"), str):
            v = str(it.get("verdict", "")).strip().lower()
            out[it["id"]] = v if v in VERDICTS else "unsure"
    return out if all(i in out for i in ids) else None


# ------------------------------------------------------------------------------ ingesta

def _value_span(text, qa, qb, value):
    toks = value.split()
    if not toks:
        return None
    rx = re.compile(r"(?<![A-Za-z0-9])(?<![A-Za-z]-)" + r"\s+".join(re.escape(t) for t in toks)
                    + r"(?![A-Za-z0-9])(?![.,]\d)")
    hits = [m.span() for m in rx.finditer(text, qa, qb)]
    return hits[0] if len(hits) == 1 else None


def _flat(text, a, b):
    return " ".join(text[a:b].split())


def _window(text, a, b, before=7, after=8):
    left = text[max(0, a - 200):a].split()
    right = text[b:b + 200].split()
    return " ".join(left[-before:] + [_flat(text, a, b)] + right[:after])


def candidates(doc, text, proposals):
    """Convierte las propuestas de un contrato en candidatos editables. Devuelve (lista, motivos)."""
    norm, idx = normalize_with_map(text)
    out, why, used = [], {}, []

    def no(reason):
        why[reason] = why.get(reason, 0) + 1

    for p in proposals:
        spans, _ = locate_quote(norm, idx, p["quote"])
        if len(spans) != 1:
            no("cita no localizada o ambigua")
            continue
        aspans, _ = locate_quote(norm, idx, p["anchor"])
        if len(aspans) != 1:
            no("ancla no localizada o ambigua")
            continue
        vs = _value_span(text, spans[0][0], spans[0][1], p["value"])
        if vs is None:
            no("cifra no encontrada en la cita")
            continue
        gid = _gid(doc, *vs)   # el id es el de la cifra tal como se propuso y se validó
        vs = expand(text, *vs)
        new = edited(text[vs[0]:vs[1]])
        if new is None or "\n" in new:
            no("cifra no editable")
            continue
        digits = _DIGITS.search(text[vs[0]:vs[1]])
        bad = clean_edit(text, vs, new, digits.group() if digits else None)
        if bad:
            no(bad)
            continue
        anchor = aspans[0]
        dist = max(anchor[0] - vs[1], vs[0] - anchor[1])
        if dist < MIN_DIST:
            no("ancla demasiado cerca")
            continue
        if any(overlaps(vs, u, 60) for u in used):
            no("cifra repetida")
            continue
        used.append(vs)
        out.append({"id": gid, "doc": doc, "span": list(vs), "orig": text[vs[0]:vs[1]],
                    "new": new, "anchor": list(anchor), "dist": dist, "what": p["what"],
                    "passage": _flat(text, *spans[0]), "anchor_text": _flat(text, *anchor),
                    "decoy": False})
    return out, why


def decoys(doc, text, cands, rng, n=MAX_DECOYS):
    """Pares de cifras iguales que nadie propuso. Casi todos son coincidencias."""
    busy = [tuple(c["span"]) for c in cands] + [tuple(c["anchor"]) for c in cands]
    free = [w for w in find_wd(text) if w["value"] > 1
            and not any(overlaps(w["span"], b, 200) for b in busy)]
    pairs = [(x, y) for i, x in enumerate(free) for y in free[i + 1:]
             if x["value"] == y["value"] and y["span"][0] - x["span"][1] >= MIN_DIST]
    rng.shuffle(pairs)
    out, used = [], []
    for x, y in pairs:
        if len(out) >= n:
            break
        if any(overlaps(s["span"], u, 0) for s in (x, y) for u in used):
            continue
        edit, anc = (x, y) if rng.random() < 0.5 else (y, x)
        vs = tuple(edit["span"])
        new = edited(text[vs[0]:vs[1]])
        if new is None or clean_edit(text, vs, new):
            continue
        used += [tuple(x["span"]), tuple(y["span"])]
        out.append({"id": _gid(doc, *vs), "doc": doc, "span": list(vs), "orig": text[vs[0]:vs[1]],
                    "new": new, "anchor": list(anc["span"]),
                    "dist": max(anc["span"][0] - vs[1], vs[0] - anc["span"][1]), "what": "",
                    "passage": _window(text, *vs), "anchor_text": _window(text, *anc["span"]),
                    "decoy": True})
    return out


def ingest(lib, docs, docs_dir):
    """Lee las propuestas, sella los candidatos y escribe los trabajos de validación."""
    sealed, stats = {}, {"proposed": 0, "editable": 0, "decoys": 0, "rejected": {}, "docs_pending": 0,
                         "per_doc": {}}
    os.makedirs(_p(lib, "validate", "in"), exist_ok=True)
    for doc, text in sorted(docs.items()):
        props, status = load_proposals(_p(lib, "proposals", doc + ".json"))
        if status != "ok":
            stats["docs_pending"] += 1
            continue
        cands, why = candidates(doc, text, props)
        rng = random.Random("decoys|" + doc)
        dec = decoys(doc, text, cands, rng)
        stats["proposed"] += len(props)
        stats["editable"] += len(cands)
        stats["decoys"] += len(dec)
        stats["per_doc"][doc] = (len(cands), len(dec))   # solo recuentos: no dicen qué huecos son
        for k, v in why.items():
            stats["rejected"][k] = stats["rejected"].get(k, 0) + v
        items = cands + dec
        rng.shuffle(items)
        sealed[doc] = {"sha": _sha(text), "items": items}
        job = _p(lib, "validate", "in", doc + ".json")
        if items:
            with open(job, "w", encoding="utf-8") as fh:
                json.dump({"contract_path": os.path.abspath(os.path.join(docs_dir, doc + ".txt")),
                           "items": [{"id": c["id"], "passage": c["passage"],
                                      "value": " ".join(c["orig"].split()),
                                      "new_value": " ".join(c["new"].split()),
                                      "anchor": c["anchor_text"]} for c in items]},
                          fh, ensure_ascii=False, indent=1)
        elif os.path.exists(job):
            os.remove(job)
    seal(sealed, _p(lib, "sealed", "cands.bin"))
    return stats


# ------------------------------------------------------------------------------ trabajos

def _job(agent, lines, inline, root="."):
    """Un trabajo para un subagente.

    Los agentes definidos en `.claude/agents` solo existen para las sesiones que arrancan
    después de crearlos. `inline` sirve para las demás: un agente general con el mismo modelo
    lee las instrucciones del fichero del agente, así el texto es idéntico al del tipo con nombre.
    """
    if not inline:
        return {"agent": agent, "prompt": lines}
    path = os.path.abspath(os.path.join(root, ".claude", "agents", agent + ".md"))
    with open(path, encoding="utf-8") as fh:
        model = re.search(r"(?m)^model:\s*(\S+)", fh.read().split("---", 2)[1]).group(1)
    return {"agent": "general-purpose", "model": model,
            "prompt": "Read %s and do exactly what it says below its header, nothing else. "
                      "Your input:\n\n%s" % (path, lines)}


def propose_jobs(lib, docs, docs_dir, pending=False, inline=False):
    jobs = []
    for doc in sorted(docs):
        out = _p(lib, "proposals", doc + ".json")
        if pending and load_proposals(out)[1] == "ok":
            continue
        jobs.append(_job(PROPOSER, "Contract file: %s\nOutput file: %s" % (
            os.path.abspath(os.path.join(docs_dir, doc + ".txt")), os.path.abspath(out)), inline))
    return jobs


def _cands(lib):
    path = _p(lib, "sealed", "cands.bin")
    return unseal(path) if os.path.exists(path) else {}


def validate_jobs(lib, pending=False, inline=False):
    jobs = []
    for v in VALIDATORS:
        for doc, info in sorted(_cands(lib).items()):
            if not info["items"]:
                continue
            out = _p(lib, "validate", "out", v, doc + ".json")
            if pending and load_verdicts(out, [c["id"] for c in info["items"]]) is not None:
                continue
            jobs.append(_job(v, "Job file: %s\nOutput file: %s" % (
                os.path.abspath(_p(lib, "validate", "in", doc + ".json")), os.path.abspath(out)), inline))
    return jobs


# --------------------------------------------------------------------------- aceptación

def accept(lib):
    """Acepta los candidatos que todos los validadores dan por ligados. Devuelve el resumen."""
    cands = _cands(lib)
    by = {v: {"real": [0, 0], "decoy": [0, 0]} for v in VALIDATORS}
    docs, n_real = {}, 0
    acc = {"real": 0, "decoy": 0}
    tot = {"real": 0, "decoy": 0}
    missing = 0
    for doc, info in sorted(cands.items()):
        ids = [c["id"] for c in info["items"]]
        verd = {v: load_verdicts(_p(lib, "validate", "out", v, doc + ".json"), ids) for v in VALIDATORS}
        if info["items"] and any(x is None for x in verd.values()):
            missing += 1
            continue
        keep = []
        for c in info["items"]:
            kind = "decoy" if c["decoy"] else "real"
            tot[kind] += 1
            votes = [verd[v][c["id"]] == "linked" for v in VALIDATORS]
            for v, yes in zip(VALIDATORS, votes):
                by[v][kind][0] += yes
                by[v][kind][1] += 1
            if all(votes):
                acc[kind] += 1
                if not c["decoy"]:
                    keep.append({k: c[k] for k in ("id", "span", "orig", "new", "anchor", "dist",
                                                   "what", "passage", "anchor_text")})
        docs[doc] = {"sha": info["sha"], "gaps": keep}
        n_real += len(keep)
    stats = {"mock": False, "proposer": PROPOSER, "validators": VALIDATORS,
             "validation": "edit", "docs": len(docs), "docs_with_gaps": sum(bool(d["gaps"]) for d in docs.values()),
             "candidates": tot["real"], "accepted": acc["real"],
             "decoys": tot["decoy"], "decoys_accepted": acc["decoy"],
             "by_validator": by, "docs_missing_verdicts": missing,
             "per_doc": sorted(len(d["gaps"]) for d in docs.values())}
    seal({"mock": False, "docs": docs}, _p(lib, "sealed", "gaps.bin"))
    with open(_p(lib, "manifest.json"), "w", encoding="utf-8") as fh:
        json.dump(stats, fh, ensure_ascii=False, indent=1)
    return stats


# ---------------------------------------------------------------------------- auditoría

def audit_jobs(lib, pending=False, inline=False):
    """Un trabajo de auditoría por contrato con candidatos. Usa la misma lista ciega, con señuelos."""
    jobs = []
    for doc, info in sorted(_cands(lib).items()):
        if not any(not c["decoy"] for c in info["items"]):
            continue
        out = _p(lib, "audit", "out", doc + ".json")
        if pending and load_audit(out, [c["id"] for c in info["items"]]) is not None:
            continue
        jobs.append(_job(AUDITOR, "Job file: %s\nOutput file: %s" % (
            os.path.abspath(_p(lib, "validate", "in", doc + ".json")), os.path.abspath(out)), inline))
    return jobs


def load_audit(path, ids):
    """Devuelve {id: (veredicto, motivo)} o None si falta, es inválido o no cubre todos los ids."""
    obj = _load_json(path)
    raw = obj.get("items") if isinstance(obj, dict) else obj
    if not isinstance(raw, list):
        return None
    out = {}
    for it in raw:
        if isinstance(it, dict) and isinstance(it.get("id"), str):
            v = str(it.get("verdict", "")).strip().lower().replace(" ", "_")
            why = it.get("why") if isinstance(it.get("why"), str) else ""
            out[it["id"]] = (v if v in AUDIT_VERDICTS else "unsure", why)
    return out if all(i in out for i in ids) else None


def _gap_key(doc, g):
    """Lo que identifica a un hueco dentro de la clave de una tanda."""
    return (doc, " ".join(g["anchor_text"].split()), " ".join(g["new"].split()))


def apply_audit(lib):
    """Deja en la biblioteca solo los huecos que el auditor confirma. Devuelve el resumen.

    La biblioteca de antes se conserva en `gaps-preaudit.bin`, y lo retirado, con el motivo
    del auditor, va a `audit-rechazados.md` para que lo lea una persona.
    """
    cands = _cands(lib)
    pre = _p(lib, "sealed", "gaps-preaudit.bin")
    cur = _p(lib, "sealed", "gaps.bin")
    if not os.path.exists(pre):
        seal(unseal(cur), pre)
    before = unseal(pre)
    st = {"auditor": AUDITOR, "docs": 0, "docs_missing": 0, "confirmed": 0, "rejected": 0, "unsure": 0,
          "decoys": 0, "decoys_flagged": 0, "validator_rejects_flagged": [0, 0], "per_doc": {}}
    after = {"mock": before.get("mock", False), "docs": {}}
    dropped, md = [], ["# Huecos retirados por la auditoría", "",
                       "Lo que el auditor no dio por defecto claro, con su motivo. Contiene la clave.", ""]
    for doc, entry in sorted(before["docs"].items()):
        items = cands.get(doc, {}).get("items", [])
        verd = load_audit(_p(lib, "audit", "out", doc + ".json"), [c["id"] for c in items])
        if not entry["gaps"]:
            after["docs"][doc] = entry
            continue
        if verd is None:
            st["docs_missing"] += 1
            after["docs"][doc] = entry      # sin auditar se queda como estaba
            continue
        st["docs"] += 1
        accepted = {g["id"] for g in entry["gaps"]}
        for c in items:
            v = verd[c["id"]][0]
            if c["decoy"]:
                st["decoys"] += 1
                st["decoys_flagged"] += v == "defect"
            elif c["id"] not in accepted:
                st["validator_rejects_flagged"][0] += v == "defect"
                st["validator_rejects_flagged"][1] += 1
        keep = []
        for g in entry["gaps"]:
            v, why = verd[g["id"]]
            st[{"defect": "confirmed", "not_defect": "rejected", "unsure": "unsure"}[v]] += 1
            if v == "defect":
                keep.append(g)
            else:
                dropped.append(list(_gap_key(doc, g)))
                md += ["## `%s` (%s): %s" % (doc, g["id"], "no es defecto" if v == "not_defect" else "dudoso"),
                       "", "- Qué cantidad: %s" % (g["what"] or "(sin descripción)"),
                       "- Pasaje: «%s»" % g["passage"],
                       "- Cambio: «%s» pasaría a ser «%s»" % (" ".join(g["orig"].split()), " ".join(g["new"].split())),
                       "- Ancla, a %d caracteres: «%s»" % (g["dist"], g["anchor_text"]),
                       "- Motivo del auditor: %s" % why, ""]
        st["per_doc"][doc] = (len(keep), len(entry["gaps"]))
        after["docs"][doc] = {"sha": entry["sha"], "gaps": keep}
    seal(after, cur)
    seal({"dropped": dropped}, _p(lib, "sealed", "audit.bin"))
    with open(_p(lib, "audit-rechazados.md"), "w", encoding="utf-8") as fh:
        fh.write("\n".join(md) + "\n")
    mpath = _p(lib, "manifest.json")
    with open(mpath, encoding="utf-8") as fh:
        manifest = json.load(fh)
    manifest["audit"] = {k: v for k, v in st.items() if k != "per_doc"}
    manifest["accepted"] = sum(len(d["gaps"]) for d in after["docs"].values())
    with open(mpath, "w", encoding="utf-8") as fh:
        json.dump(manifest, fh, ensure_ascii=False, indent=1)
    return st


def audit_dropped(lib):
    """Huecos que la auditoría, de modelo o humana, retiró, como claves (contrato, ancla, valor nuevo)."""
    out = set()
    for name in ("audit.bin", "human.bin"):      # el auditor y, si la hay, la persona
        path = _p(lib, "sealed", name)
        if os.path.exists(path):
            out |= {tuple(x) for x in unseal(path)["dropped"]}
    return out


def load_library(lib):
    """Devuelve (huecos_por_contrato, resumen) o (None, None) si no hay biblioteca."""
    path = _p(lib, "sealed", "gaps.bin")
    if not os.path.exists(path):
        return None, None
    data = unseal(path)
    with open(_p(lib, "manifest.json"), encoding="utf-8") as fh:
        stats = json.load(fh)
    return data["docs"], stats


def audit(lib, n, seed=0):
    """Muestra de huecos aceptados para que la revise una persona. Devuelve el markdown."""
    docs, _ = load_library(lib)
    rows = [(doc, g) for doc, d in sorted((docs or {}).items()) for g in d["gaps"]]
    random.Random("audit|%s" % seed).shuffle(rows)
    L = ["# Auditoría humana de huecos sustantivos", "",
         "Para cada hueco: si la cifra del pasaje cambiara como se indica y el ancla no, ¿sería un "
         "defecto real que un revisor cuidadoso debe señalar? Marca sí, no o dudoso.", ""]
    for i, (doc, g) in enumerate(rows[:n], 1):
        L += ["## %d. `%s` (%s)" % (i, doc, g["id"]), "",
              "- Qué cantidad: %s" % (g["what"] or "(sin descripción)"),
              "- Pasaje: «%s»" % g["passage"],
              "- Cambio: «%s» pasaría a ser «%s»" % (" ".join(g["orig"].split()), " ".join(g["new"].split())),
              "- Ancla, a %d caracteres: «%s»" % (g["dist"], g["anchor_text"]),
              "- [ ] sí   [ ] no   [ ] dudoso", ""]
    return "\n".join(L) + "\n", min(n, len(rows)), len(rows)


def mock_library(lib, docs, seed=0):
    """Biblioteca SIMULADA: pares de cifras iguales tomados al azar. Solo para probar la tubería."""
    out = {}
    for doc, text in sorted(docs.items()):
        gaps = decoys(doc, text, [], random.Random("mockgaps|%s|%s" % (seed, doc)), n=4)
        out[doc] = {"sha": _sha(text), "gaps": [
            {k: g[k] for k in ("id", "span", "orig", "new", "anchor", "dist", "what", "passage",
                               "anchor_text")} for g in gaps]}
    n = sum(len(d["gaps"]) for d in out.values())
    stats = {"mock": True, "proposer": "simulado", "validators": [], "docs": len(out),
             "docs_with_gaps": sum(bool(d["gaps"]) for d in out.values()), "candidates": n,
             "accepted": n, "decoys": 0, "decoys_accepted": 0, "by_validator": {},
             "docs_missing_verdicts": 0, "per_doc": sorted(len(d["gaps"]) for d in out.values())}
    seal({"mock": True, "docs": out}, _p(lib, "sealed", "gaps.bin"))
    with open(_p(lib, "manifest.json"), "w", encoding="utf-8") as fh:
        json.dump(stats, fh, ensure_ascii=False, indent=1)
    return stats
