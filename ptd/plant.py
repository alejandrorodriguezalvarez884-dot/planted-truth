"""Plantado determinista de defectos sobre contratos reales.

Tres familias formales, todas relacionales (el pasaje editado es fluido por sí solo; el
defecto solo existe en relación con otra parte del documento):

  wd    cifra en letras y en números que no coinciden       "thirty (30) days" -> "thirty (90) days"
  xref  referencia cruzada rota o equivocada                 "Section 4.4" -> "Section 27.4"
  term  término definido sustituido por uno no definido      "Confidential Information" -> "Proprietary Information"

Y una sustantiva, que solo se planta si hay biblioteca de huecos validados (ver `gaps.py`):

  sub   cantidad coherente por sí sola que otro pasaje contradice   "six (6) months" -> "seven (7) months"

Cada familia tiene niveles con una hipótesis a priori de dificultad (tier 1 fácil, 4 sutil).
El orden real lo dicen los datos, no esta tabla.
"""
import hashlib
import os
import random
import re

from .textutil import normalize, normalize_with_map

TIER = {
    "wd_far": 1, "xref_ghost": 1,
    "wd_near": 2, "xref_far": 2, "term_role": 2,
    "xref_sibling": 3, "term_variant": 3,
    "sub_near": 4, "sub_far": 4,
}
SUB_NEAR = 4000  # caracteres entre la cifra y su ancla por debajo de los cuales el hueco es "cercano"
FAMILY = {k: k.split("_")[0] for k in TIER}

DESCRIPCION = {
    "wd_far": "letras y cifra no coinciden (valor muy distinto)",
    "wd_near": "letras y cifra no coinciden (valor cercano)",
    "xref_ghost": "referencia a una sección que no existe",
    "xref_far": "referencia a una sección existente de otro artículo",
    "xref_sibling": "referencia a la sección vecina equivocada",
    "term_role": "nombre de parte que el contrato no define (residuo de plantilla)",
    "term_variant": "variante no definida de un término definido",
    "sub_near": "cantidad que contradice a otro pasaje cercano",
    "sub_far": "cantidad que contradice a otro pasaje lejano",
}

# ----------------------------------------------------------------------------- números

_UNITS = {w: i for i, w in enumerate(
    "zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen "
    "fifteen sixteen seventeen eighteen nineteen".split())}
_TENS = {w: 10 * (i + 2) for i, w in enumerate(
    "twenty thirty forty fifty sixty seventy eighty ninety".split())}
_NUMWORDS = set(_UNITS) | set(_TENS) | {"hundred", "and"}


def parse_number_words(tokens):
    cur, seen = 0, False
    for t in tokens:
        if t == "and":
            continue
        if t in _UNITS:
            cur += _UNITS[t]
            seen = True
        elif t in _TENS:
            cur += _TENS[t]
            seen = True
        elif t == "hundred":
            cur = (cur or 1) * 100
            seen = True
        else:
            return None
    return cur if seen else None


_WD = re.compile(r"(?<![A-Za-z])((?:[A-Za-z]+[ -]){0,4}[A-Za-z]+)[ ]?\((\d{1,3})\)")


def _mostly_upper(s):
    letters = [c for c in s if c.isalpha()]
    return bool(letters) and sum(c.isupper() for c in letters) / len(letters) > 0.7


def find_wd(text):
    out = []
    for m in _WD.finditer(text):
        words = m.group(1)
        toks = re.split(r"[ -]+", words)
        k = len(toks)
        while k > 0 and toks[k - 1].lower() in _NUMWORDS:
            k -= 1
        num_toks = [t.lower() for t in toks[k:]]
        while num_toks and num_toks[0] == "and":
            num_toks = num_toks[1:]
            k += 1
        if not num_toks:
            continue
        val = parse_number_words(num_toks)
        if val is None or val != int(m.group(2)) or val == 0:
            continue
        # inicio de la frase numérica dentro del match
        prefix = re.match(r"(?:[A-Za-z]+[ -]+){%d}" % k, words)
        start = m.start(1) + (prefix.end() if prefix else 0)
        ctx = text[max(0, start - 40):m.end() + 40]
        if _mostly_upper(ctx):
            continue
        out.append({"family": "wd", "span": (start, m.end()), "digits": (m.start(2), m.end(2)),
                    "value": val, "levels": ["wd_far", "wd_near"]})
    return out


def wd_new_value(val, kind):
    if kind == "wd_far":
        new = val * 3 if val * 3 <= 999 else max(1, val // 3)
    else:
        new = val + 1 if val <= 12 else val + 5
    return new if new != val else val + 2


# ------------------------------------------------------------------- secciones y referencias

_HEAD_SUB = re.compile(
    r"(?m)^[ \t]*(?:(?:Section|SECTION|Sec\.)[ \t]+)?(\d{1,2})\.(\d{1,2})\.?(?=[ \t]+\S)")
_ANY_SUB = re.compile(r"(?<![\d.])(\d{1,2})\.(\d{1,2})(?![\d])")
_XREF = re.compile(r"\b(Section|section)[ \t\n]+(\d{1,2})\.(\d{1,2})(?!\.?\d)")
_STATUTE = re.compile(r"(DFAR|FAR|Code|Act|U\.S\.C\.|Rule|Regulation|CFR)\s*$")


def find_headings(text):
    """Secciones 'X.Y' que existen como encabezado (inicio de línea)."""
    heads = {}
    for m in _HEAD_SUB.finditer(text):
        a, b = int(m.group(1)), int(m.group(2))
        if 0 < a <= 40 and b <= 60:
            heads.setdefault((a, b), {"pos": m.start(), "sub_str": m.group(2)})
    return heads


def find_xref(text, heads=None):
    heads = find_headings(text) if heads is None else heads
    if len(heads) < 6:
        return []
    arts = sorted({a for a, _ in heads})
    max_any = max([int(m.group(1)) for m in _ANY_SUB.finditer(text)] + arts)
    out = []
    for m in _XREF.finditer(text):
        line_start = text.rfind("\n", 0, m.start()) + 1
        if text[line_start:m.start()].strip() == "":
            continue  # es un encabezado, no una referencia
        before = text[max(0, m.start() - 14):m.start()]
        if re.search(r"\bthis\s+$", before, re.I) or _STATUTE.search(before):
            continue
        a, b = int(m.group(2)), int(m.group(3))
        if (a, b) not in heads:
            continue
        # la referencia no debe estar dentro de la propia sección a la que apunta
        own = max([h["pos"] for k, h in heads.items() if h["pos"] <= m.start()] or [-1])
        if own == heads[(a, b)]["pos"]:
            continue
        width = len(m.group(3))
        sib = [(a, b + d) for d in (1, -1) if (a, b + d) in heads]
        far = [(x, y) for (x, y) in heads if abs(x - a) >= 2]
        levels = ["xref_ghost"] + (["xref_far"] if far else []) + (["xref_sibling"] if sib else [])
        out.append({"family": "xref", "span": (m.start(), m.end()),
                    "num": (m.start(2), m.end(3)), "target": (a, b), "width": width,
                    "sib": sib, "far": sorted(far), "max_art": max_any, "levels": levels})
    return out


def xref_new_target(slot, kind, rng, text):
    a, b = slot["target"]
    w = slot["width"]
    if kind == "xref_sibling":
        x, y = slot["sib"][0]
    elif kind == "xref_far":
        x, y = rng.choice(slot["far"])
    else:
        for k in range(3, 40):
            x, y = slot["max_art"] + k, max(1, b)
            cand = "%d.%s" % (x, str(y).zfill(w))
            if cand not in text:
                break
    return "%d.%s" % (x, str(y).zfill(w))


# ------------------------------------------------------------------------ términos definidos

_DEF_PAREN = re.compile(
    r"\((?:[A-Za-z,]+\s+){0,4}[\"“]([A-Z][A-Za-z&\- ]{2,40}?)[\"”]\s*\)")
_DEF_MEANS = re.compile(
    r"[\"“]([A-Z][A-Za-z&\- ]{2,40}?)[\"”]\s+(?:shall\s+)?"
    r"(?:means?|ha(?:s|ve)\s+the\s+meaning|refers?\s+to)\b")

ROLE_ALTS = {
    "Company": ["Corporation", "Client", "Customer"],
    "Contractor": ["Consultant", "Vendor", "Supplier", "Provider"],
    "Distributor": ["Reseller", "Dealer", "Agent"],
    "Reseller": ["Distributor", "Dealer"],
    "Licensor": ["Owner", "Provider", "Vendor"],
    "Licensee": ["Customer", "Client", "Distributor"],
    "Supplier": ["Vendor", "Manufacturer", "Seller"],
    "Customer": ["Client", "Buyer", "Purchaser"],
    "Buyer": ["Purchaser", "Customer"],
    "Seller": ["Vendor", "Supplier"],
    "Purchaser": ["Buyer", "Customer"],
    "Vendor": ["Supplier", "Seller"],
    "Consultant": ["Contractor", "Advisor"],
    "Manufacturer": ["Supplier", "Producer"],
    "Sponsor": ["Advertiser", "Promoter"],
    "Agent": ["Representative", "Distributor"],
    "Client": ["Customer", "Purchaser"],
    "Provider": ["Vendor", "Supplier", "Contractor"],
    "Developer": ["Contractor", "Vendor"],
    "Publisher": ["Distributor", "Licensee"],
    "Professional": ["Endorser", "Consultant", "Athlete"],
    "Franchisee": ["Licensee", "Operator"],
    "Franchisor": ["Licensor", "Owner"],
    "Lessor": ["Landlord", "Owner"],
    "Lessee": ["Tenant", "Occupant"],
    "Dealer": ["Distributor", "Reseller"],
    "Operator": ["Manager", "Contractor"],
    "Owner": ["Proprietor", "Licensor"],
}

WORD_ALTS = {
    "Confidential": ["Proprietary"], "Information": ["Materials", "Data"],
    "Effective": ["Commencement", "Start"], "Initial": ["Original", "First"],
    "Products": ["Goods"], "Product": ["Item"], "Services": ["Deliverables"],
    "Fees": ["Charges"], "Fee": ["Charge"], "Term": ["Period"], "Period": ["Term"],
    "Territory": ["Region"], "Property": ["Assets"], "Trademarks": ["Marks"],
    "Marks": ["Trademarks"], "Licensed": ["Authorized"], "Software": ["Programs"],
    "Documentation": ["Manuals"], "Indemnified": ["Protected"], "Receiving": ["Recipient"],
    "Disclosing": ["Furnishing"], "Sales": ["Revenues"], "Revenue": ["Sales"],
    "Revenues": ["Sales"], "Notice": ["Notification"], "Customer": ["Client"],
    "Customers": ["Clients"], "Price": ["Rate"], "Payment": ["Remittance"],
    "Renewal": ["Extension"], "Termination": ["Cancellation"], "Business": ["Working"],
    "Equipment": ["Hardware"], "Deliverables": ["Work Product"], "Site": ["Website"],
    "Content": ["Materials"], "Launch": ["Release"], "Purchase": ["Order"],
}
_SINGLE_OK = {"Products", "Services", "Territory", "Documentation", "Trademarks", "Software",
              "Deliverables", "Equipment", "Customers"}


def find_defined_terms(text):
    terms = {}
    for rx in (_DEF_PAREN, _DEF_MEANS):
        for m in rx.finditer(text):
            t = m.group(1).strip()
            if t and not t.isupper():
                terms.setdefault(t, m.end())
    return terms


def _absent(text_lower, phrase):
    p = re.escape(phrase.lower())
    return re.search(r"(?<![a-z])" + p + r"(?:s|es)?(?![a-z])", text_lower) is None


def _uses(text, term, def_pos, all_terms, min_gap=1500):
    rx = re.compile(r"(?<![A-Za-z\"“'\-])" + re.escape(term) + r"(?![A-Za-z\"”\-])")
    longer = [u for u in all_terms if u != term and term in u]
    out = []
    for m in rx.finditer(text):
        if m.start() < def_pos + min_gap:
            continue
        ctx = text[max(0, m.start() - 40):m.end() + 40]
        if _mostly_upper(ctx):
            continue
        nxt = text[m.end():m.end() + 2]
        if len(nxt) == 2 and nxt[0] == " " and nxt[1].isupper():
            continue  # forma parte de una expresión en mayúsculas más larga
        prev = text[max(0, m.start() - 25):m.start()]
        pm = re.search(r"([A-Za-z]+)\s+$", prev)
        if pm and pm.group(1)[0].isupper() and pm.group(1).lower() not in (
                "the", "a", "an", "if", "each", "such", "all", "any", "no", "upon", "and", "or"):
            continue
        if any(text[max(0, m.start() - len(u)):m.end() + len(u)].find(u) >= 0 for u in longer):
            continue
        out.append(m.span())
    return out


def find_term(text):
    terms = find_defined_terms(text)
    low = text.lower()
    out = []
    for t, dpos in terms.items():
        uses = None
        if t in ROLE_ALTS:
            alt = next((r for r in ROLE_ALTS[t] if _absent(low, r)), None)
            if alt:
                uses = _uses(text, t, dpos, terms)
                if len(uses) >= 3:
                    for sp in uses:
                        out.append({"family": "term", "span": sp, "term": t, "new": alt,
                                    "levels": ["term_role"]})
            continue
        words = t.split(" ")
        if len(words) == 1 and t not in _SINGLE_OK:
            continue
        if len(words) > 4:
            continue
        new = None
        for i, w in enumerate(words):
            for alt in WORD_ALTS.get(w, []):
                cand = " ".join(words[:i] + [alt] + words[i + 1:])
                if _absent(low, cand):
                    new = cand
                    break
            if new:
                break
        if not new:
            continue
        uses = _uses(text, t, dpos, terms)
        if len(uses) >= 2:
            for sp in uses:
                out.append({"family": "term", "span": sp, "term": t, "new": new,
                            "levels": ["term_variant"]})
    return out


# ------------------------------------------------------------------------- sustantivos

def find_sub(text, gaps):
    """Huecos de la biblioteca que siguen encajando en el texto."""
    out = []
    for g in gaps or []:
        a, b = g["span"]
        if text[a:b] != g["orig"]:
            continue
        out.append({"family": "sub", "span": (a, b), "anchor": tuple(g["anchor"]), "new": g["new"],
                    "dist": g["dist"], "levels": ["sub_near" if g["dist"] < SUB_NEAR else "sub_far"]})
    return out


def _pick_sub(cands, n, taken, rng, min_gap=250, head=400):
    """Como `_pick`, pero el ancla también ocupa sitio: nada más se edita encima de ella."""
    pool = [c for c in cands if c["span"][0] >= head]
    rng.shuffle(pool)
    got = []
    for c in pool:
        if len(got) >= n:
            break
        mine = [c["span"], c["anchor"]]
        if all(abs(m[0] - t["span"][0]) >= min_gap and not (m[0] < t["span"][1] and t["span"][0] < m[1])
               for m in mine for t in taken):
            got.append(c)
            taken.append(c)
            taken.append({"span": c["anchor"]})
    return got


# ------------------------------------------------------------------------------ selección

def census(text):
    heads = find_headings(text)
    return {"wd": find_wd(text), "xref": find_xref(text, heads), "term": find_term(text),
            "headings": len(heads)}


def _pick(cands, n, taken, rng, min_gap=250, head=400, pred=None, distinct=None):
    pool = [c for c in cands if c["span"][0] >= head and (pred is None or pred(c))]
    rng.shuffle(pool)
    got, seen = [], set()
    for c in pool:
        if len(got) >= n:
            break
        if distinct and distinct(c) in seen:
            continue
        if all(abs(c["span"][0] - t["span"][0]) >= min_gap
               and not (c["span"][0] < t["span"][1] and t["span"][0] < c["span"][1]) for t in taken):
            got.append(c)
            taken.append(c)
            if distinct:
                seen.add(distinct(c))
    return got


def choose_slots(text, rng, gaps=None, c=None, fill=False, min_plant=4):
    """Elige los huecos de un documento. Devuelve None si no da para un mínimo.

    Con huecos sustantivos se plantan menos formales, para que el total siga cabiendo en el
    tope de hallazgos del revisor. Sin ellos el resultado es el de siempre. `c` es un censo ya
    hecho, para quien necesite filtrar candidatos antes de elegir. Con `fill`, las referencias
    cruzadas que falten se sustituyen por cifras en letra y número.
    """
    c = census(text) if c is None else c
    taken = []
    sub = _pick_sub(find_sub(text, gaps), 3, taken, rng) if gaps else []
    n_xr, n_wd = (2, 1) if sub else (3, 2)
    full = lambda s: len(s["levels"]) == 3
    xr = _pick(c["xref"], n_xr, taken, rng, pred=full)
    if len(xr) < n_xr:
        xr += _pick(c["xref"], n_xr - len(xr), taken, rng)
    wd = _pick(c["wd"], n_wd + (n_xr - len(xr) if fill else 0), taken, rng)
    role = _pick(c["term"], 1, taken, rng, pred=lambda s: s["levels"] == ["term_role"])
    var = _pick(c["term"], 1, taken, rng, pred=lambda s: s["levels"] == ["term_variant"])
    # huecos de control que nunca se editan (fantasmas): miden falsas alarmas
    ph = (_pick(c["xref"], 1, taken, rng) + _pick(c["wd"], 1, taken, rng) +
          _pick(c["term"], 1, taken, rng))
    slots = []
    for group, name in ((sub, "s"), (xr, "x"), (wd, "w"), (role, "r"), (var, "v"), (ph, "p")):
        for i, s in enumerate(group):
            s = dict(s)
            s["slot"] = "%s%d" % (name, i + 1)
            s["control"] = name == "p"
            slots.append(s)
    n_plant = sum(not s["control"] for s in slots)
    return slots if n_plant >= min_plant else None


_XREF_ROT = {"A": ["xref_ghost", "xref_far", "xref_sibling"],
             "B": ["xref_far", "xref_sibling", "xref_ghost"]}
_WD_ROT = {"A": ["wd_far", "wd_near"], "B": ["wd_near", "wd_far"]}


def assign_levels(slots, kind):
    """Nivel de cada hueco en la variante `kind` (A, B o clean). None = sin editar."""
    out = {}
    if kind == "clean":
        return {s["slot"]: None for s in slots}
    xi = wi = 0
    subs = [s["slot"] for s in slots if s["family"] == "sub"]
    # con tres sustantivos, uno queda sin editar y hace de control; cuál, depende de la variante
    sub_off = {"A": subs[-1:], "B": subs[:1]}[kind] if len(subs) >= 3 else (
        subs[:1] if kind == "B" and len(subs) == 2 else [])
    for s in slots:
        if s["control"] or s["slot"] in sub_off:
            out[s["slot"]] = None
        elif s["family"] == "xref":
            want = _XREF_ROT[kind][xi % 3]
            xi += 1
            if want not in s["levels"]:
                want = next(l for l in ("xref_far", "xref_sibling", "xref_ghost") if l in s["levels"])
            out[s["slot"]] = want
        elif s["family"] == "wd":
            out[s["slot"]] = _WD_ROT[kind][wi % 2]
            wi += 1
        else:
            out[s["slot"]] = s["levels"][0]
    return out


def build_variant(text, slots, levels, rng, universe=None):
    """Aplica las ediciones. Devuelve (texto_variante, registros_de_clave).

    `universe` es el texto donde una referencia fantasma no debe existir, si es más amplio que
    el que se edita.
    """
    edits = []
    for s in slots:
        lvl = levels[s["slot"]]
        if lvl is None:
            edits.append((s, None, None, None))
            continue
        if s["family"] == "wd":
            a, b = s["digits"]
            new = str(wd_new_value(s["value"], lvl))
        elif s["family"] == "xref":
            a, b = s["num"]
            new = xref_new_target(s, lvl, rng, universe or text)
        else:
            a, b = s["span"]
            new = s["new"]
        edits.append((s, (a, b), new, lvl))
    order = sorted(edits, key=lambda e: e[0]["span"][0])
    out, cursor, shift, recs = [], 0, 0, []
    for s, rng_ab, new, lvl in order:
        s0, s1 = s["span"]
        if rng_ab is None:
            recs.append((s, lvl, s0 + shift, s1 + shift, text[s0:s1], text[s0:s1]))
            continue
        a, b = rng_ab
        out.append(text[cursor:a])
        out.append(new)
        cursor = b
        new_s0 = s0 + shift
        shift += len(new) - (b - a)
        new_s1 = s1 + shift
        recs.append((s, lvl, new_s0, new_s1, text[s0:s1], text[s0:a] + new + text[b:s1]))
    out.append(text[cursor:])
    vtext = "".join(out)
    vnorm, _ = normalize_with_map(vtext)
    deltas = sorted((e[1][1], len(e[2]) - (e[1][1] - e[1][0])) for e in edits if e[1] is not None)
    moved = lambda x: x + sum(d for end, d in deltas if end <= x)
    key = []
    for s, lvl, n0, n1, orig, newtxt in recs:
        assert vtext[n0:n1] == newtxt, "desfase de offsets en %s" % s["slot"]
        anchor = None
        if s["family"] == "sub":
            anchor = [moved(s["anchor"][0]), moved(s["anchor"][1])]
            assert vtext[anchor[0]:anchor[1]] == text[s["anchor"][0]:s["anchor"][1]], \
                "el ancla de %s ha cambiado" % s["slot"]
        sig = None
        if lvl is not None:
            cand = normalize(newtxt)
            if s["family"] == "term":
                cand = normalize(s["new"])
            if vnorm.count(cand) == 1:
                sig = cand
        key.append({
            "slot": s["slot"], "family": s["family"], "kind": lvl,
            "tier": TIER.get(lvl), "planted": lvl is not None, "control": s["control"],
            "span": [n0, n1], "orig": orig, "new": newtxt if lvl else None, "signature": sig,
            "context": vtext[max(0, n0 - 90):n1 + 90].replace("\n", " "),
            "pos_frac": round(n0 / max(1, len(vtext)), 3),
            "anchor": anchor, "dist": s.get("dist"),
            "anchor_context": " ".join(vtext[anchor[0]:anchor[1]].split()) if anchor else None,
        })
    return vtext, key


def vid(seed, doc, kind):
    return "V" + hashlib.sha1(("%s|%s|%s" % (seed, doc, kind)).encode()).hexdigest()[:6].upper()


def load_docs(docs_dir):
    docs = {}
    for fn in sorted(os.listdir(docs_dir)):
        if fn.endswith(".txt"):
            with open(os.path.join(docs_dir, fn), encoding="utf-8") as fh:
                docs[fn[:-4]] = fh.read()
    return docs


def plant_run(docs_dir, n_docs, kinds, seed, library=None, exclude=()):
    """Genera todas las variantes de una tanda. Devuelve (variantes, clave).

    `library` es el mapa de huecos sustantivos por contrato. Si se pasa, solo entran los
    contratos que tienen alguno y cuyo texto no ha cambiado desde que se validaron.
    """
    rng = random.Random(seed)
    docs = load_docs(docs_dir)
    names = [n for n in sorted(docs) if not any(n.startswith(x) for x in exclude)]
    rng.shuffle(names)
    variants, key = [], {}
    used = 0
    for name in names:
        if used >= n_docs:
            break
        text = docs[name]
        gaps = None
        if library is not None:
            entry = library.get(name) or {}
            gaps = entry.get("gaps") if entry.get("sha") == hashlib.sha1(
                text.encode("utf-8")).hexdigest()[:12] else None
            if not gaps:
                continue
        slots = choose_slots(text, random.Random("%s|%s" % (seed, name)), gaps)
        if not slots or (gaps and not any(s["family"] == "sub" for s in slots)):
            continue
        used += 1
        for kind in kinds:
            levels = assign_levels(slots, kind)
            vtext, recs = build_variant(text, slots, levels, random.Random("%s|%s|%s" % (seed, name, kind)))
            v = vid(seed, name, kind)
            variants.append((v, vtext))
            key[v] = {"doc": name, "kind": kind, "slots": recs}
    variants.sort(key=lambda x: x[0])
    return variants, key
