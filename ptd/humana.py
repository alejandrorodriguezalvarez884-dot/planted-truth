"""Auditoría humana desde el móvil: una página con una tarjeta por hueco y un código de vuelta.

La página lleva la clave (todos los huecos, con su edición y su ancla), así que es para una
persona. Los datos van codificados dentro del HTML para que nadie los lea por accidente con
grep o Read. La persona marca cada tarjeta y al final copia un código corto; `apply` lo lee,
lo compara con el auditor y guarda en cada biblioteca lo que la persona no da por defecto.
"""
import base64
import hashlib
import json
import os
import random
import re
from collections import defaultdict

from . import gaps as gaps_mod
from . import pool
from .plant import load_docs
from .score import MAX_FINDINGS, load_findings
from .seal import seal, unseal

PREFIX = "PTDAUD1"
CONTEXT = 380           # caracteres de contexto a cada lado
VERDICTS = {"d": "defect", "n": "not_defect", "u": "unsure"}


def _clean(s):
    """Líneas cortas a texto corrido, conservando los saltos de párrafo."""
    s = re.sub(r"[ \t]*\n[ \t]*\n\s*", "\u0000", s)
    return " ".join(s.split()).replace("\u0000", "\n\n").replace(" \n\n", "\n\n").replace("\n\n ", "\n\n")


def _context(text, a, b, n=CONTEXT):
    """(antes, tramo, después) alrededor de text[a:b], cortando por palabras."""
    lo = max(0, a - n)
    if lo:
        cut = text.find(" ", lo, a)
        lo = cut + 1 if cut != -1 else lo
    hi = min(len(text), b + n)
    if hi < len(text):
        cut = text.rfind(" ", b, hi)
        hi = cut if cut != -1 else hi
    pre, post = _clean(text[lo:a]), _clean(text[b:hi])
    if text[lo:a][-1:].isspace():
        pre += " "
    if text[b:hi][:1].isspace():
        post = " " + post
    return ("… " if lo else "") + pre, " ".join(text[a:b].split()), post + (" …" if hi < len(text) else "")


def _gap_items(lib, docs_dir, seed):
    cur = gaps_mod._p(lib, "sealed", "gaps.bin")
    if not os.path.exists(cur):
        return []
    pre = gaps_mod._p(lib, "sealed", "gaps-preaudit.bin")
    data = unseal(pre if os.path.exists(pre) else cur)
    docs = load_docs(docs_dir) if docs_dir and os.path.isdir(docs_dir) else {}
    cands = gaps_mod._cands(lib) if os.path.isdir(gaps_mod._p(lib, "validate", "in")) else {}
    out = []
    for doc, entry in sorted(data["docs"].items()):
        if not entry["gaps"]:
            continue
        ids = [c["id"] for c in cands.get(doc, {}).get("items", [])]
        verd = gaps_mod.load_audit(gaps_mod._p(lib, "audit", "out", doc + ".json"), ids) if ids else None
        text = docs.get(doc)
        if text is not None and gaps_mod._sha(text) != entry.get("sha"):
            text = None                      # el contrato cambió: mejor sin contexto que con uno falso
        for g in entry["gaps"]:
            if text is not None:
                p_pre, p_hit, p_post = _context(text, *g["span"])
                a_pre, a_hit, a_post = _context(text, *g["anchor"])
            else:
                p_pre, p_hit, p_post = "", " ".join(g["orig"].split()), ""
                a_pre, a_hit, a_post = "", g["anchor_text"], ""
                i = g["passage"].find(g["orig"])
                if i != -1:
                    p_pre, p_post = g["passage"][:i], g["passage"][i + len(g["orig"]):]
            v = verd.get(g["id"]) if verd else None
            group = "rechazado" if v and v[0] != "defect" else "resto"
            if doc.startswith("azulsa") and group == "resto":
                group = "azulsa"
            out.append({"id": g["id"], "kind": "gap", "group": group, "lib": os.path.basename(lib.rstrip("/")),
                        "doc": doc, "what": g.get("what") or "", "pre": p_pre, "orig": p_hit,
                        "new": " ".join(g["new"].split()), "post": p_post,
                        "apre": a_pre, "ahit": a_hit, "apost": a_post, "dist": g["dist"],
                        "aud": {"v": v[0], "why": v[1]} if v else None, "finds": [],
                        "key": list(gaps_mod._gap_key(doc, g))})
    return out


def _control_items(works, audit_dropped):
    """Controles sin editar que algún modelo señala en todas sus pasadas (dos o más)."""
    if not works:
        return []
    obs = pool.load(works, audit_dropped)[0]
    cells = defaultdict(list)
    for o in obs:
        if not o["planted"]:
            cells[(o["vid"], o["slot"], pool._model(o["agent"]))].append(o["flagged"])
    stable = defaultdict(set)
    for (vid, slot, model), fl in cells.items():
        if len(fl) >= 2 and all(fl):
            stable[(vid, slot)].add(model)
    out = []
    for (vid, slot), models in sorted(stable.items()):
        item = None
        for work in works:
            key = unseal(os.path.join(work, "sealed", "key.bin"))["variants"]
            if vid not in key:
                continue
            with open(os.path.join(work, "manifest.json"), encoding="utf-8") as fh:
                m = json.load(fh)
            info = key[vid]
            s = next(x for x in info["slots"] if x["slot"] == slot)
            if item is None:
                with open(os.path.join(work, "variants", vid + ".txt"), encoding="utf-8") as fh:
                    vtext = fh.read()
                pre, hit, post = _context(vtext, *s["span"])
                item = {"id": "K" + hashlib.sha1(("%s|%s" % (vid, slot)).encode()).hexdigest()[:7].upper(),
                        "kind": "control", "group": "control", "lib": "", "doc": info["doc"],
                        "what": "Lo señalan en todas sus pasadas: %s" % ", ".join(sorted(models)),
                        "pre": pre, "orig": hit, "new": "", "post": post,
                        "apre": "", "ahit": "", "apost": "", "dist": 0, "aud": None, "finds": [], "key": []}
                if s.get("anchor"):
                    item["apre"], item["ahit"], item["apost"] = _context(vtext, *s["anchor"])
                    item["dist"] = s.get("dist", 0)
            results = unseal(os.path.join(work, "sealed", "score.bin"))["reviews"]
            for agent, per in results.items():
                rec = per.get(vid, {})
                hits = rec.get("hits") or {}
                idx = hits.get(slot, hits.get(str(slot), []))
                if not idx:
                    continue
                fs, _ = load_findings(os.path.join(work, "reviews", agent, vid + ".json"),
                                      m.get("max_findings", MAX_FINDINGS))
                for i in idx:
                    if i < len(fs) and fs[i]["issue"]:
                        txt = "%s: %s" % (pool._model(agent), " ".join(fs[i]["issue"].split()))
                        if txt not in item["finds"]:
                            item["finds"].append(txt)
        if item:
            item["finds"] = item["finds"][:6]
            out.append(item)
    return out


def collect(pairs, works=(), seed=0):
    """Tarjetas en el orden en que conviene verlas: retirados, controles, azulsa y el resto al azar."""
    items, dropped = [], set()
    for lib, docs_dir in pairs:
        items += _gap_items(lib, docs_dir, seed)
        dropped |= gaps_mod.audit_dropped(lib)
    items += _control_items(list(works), dropped)
    rng = random.Random("humana|%s" % seed)
    order = {"rechazado": 0, "control": 1, "azulsa": 2, "resto": 3}
    keyed = [(order[it["group"]], rng.random() if it["group"] == "resto" else 0, it["doc"], it["id"], it)
             for it in items]
    keyed.sort(key=lambda t: t[:4])
    return [t[4] for t in keyed]


def digest(items):
    return hashlib.sha1("|".join(it["id"] for it in items).encode()).hexdigest()[:8]


def build(pairs, works, out_dir, seed=0):
    """Escribe la página y el índice sellado. Devuelve el resumen (solo recuentos)."""
    items = collect(pairs, works, seed)
    os.makedirs(out_dir, exist_ok=True)
    public = [{k: v for k, v in it.items() if k != "key"} for it in items]
    blob = base64.b64encode(json.dumps({"hash": digest(items), "items": public},
                                       ensure_ascii=False).encode("utf-8")).decode("ascii")
    with open(os.path.join(out_dir, "index.html"), "w", encoding="utf-8") as fh:
        fh.write(PAGE.replace("__DATA__", blob))
    seal({"hash": digest(items), "items": items}, os.path.join(out_dir, "items.bin"))
    groups = defaultdict(int)
    for it in items:
        groups[it["group"]] += 1
    return {"n": len(items), "groups": dict(groups), "hash": digest(items),
            "with_context": sum(bool(it["pre"] or it["post"]) for it in items)}


def parse(code):
    """Devuelve (hash, veredictos por posición, notas por posición)."""
    code = "".join(code.split())
    parts = code.split(".")
    if len(parts) < 3 or parts[0] != PREFIX:
        raise ValueError("el código no empieza por %s" % PREFIX)
    verdicts = parts[2]
    if set(verdicts) - set("dnu-"):
        raise ValueError("el código tiene veredictos que no conozco")
    notes = {}
    if len(parts) > 3 and parts[3]:
        raw = parts[3] + "=" * (-len(parts[3]) % 4)
        notes = {int(k): str(v) for k, v in json.loads(base64.urlsafe_b64decode(raw).decode("utf-8")).items()}
    return parts[1], verdicts, notes


def apply(code, out_dir, pairs):
    """Guarda la auditoría humana. Devuelve recuentos; las notas van a un fichero aparte."""
    index = unseal(os.path.join(out_dir, "items.bin"))
    h, verdicts, notes = parse(code)
    if h != index["hash"]:
        raise ValueError("el código es de otra versión de la página (%s, y la guardada es %s)" % (h, index["hash"]))
    items = index["items"]
    if len(verdicts) != len(items):
        raise ValueError("el código trae %d veredictos y la página tiene %d tarjetas" % (len(verdicts), len(items)))
    st = {"n": len(items), "answered": 0, "notes": len(notes),
          "groups": defaultdict(lambda: {"n": 0, "defect": 0, "not_defect": 0, "unsure": 0}),
          "fable_confirmed": [0, 0], "fable_rejected": [0, 0], "dropped": {}, "restorable": 0}
    by_lib = defaultdict(lambda: {"verdicts": {}, "dropped": []})
    md = ["# Notas de la auditoría humana", "", "Contiene la clave.", ""]
    for i, (it, c) in enumerate(zip(items, verdicts)):
        if i in notes:
            md += ["## %d. `%s` (%s)" % (i + 1, it["doc"], it["id"]), "", notes[i], ""]
        if c == "-":
            continue
        v = VERDICTS[c]
        st["answered"] += 1
        g = st["groups"][it["group"]]
        g["n"] += 1
        g[v] += 1
        if it["kind"] != "gap":
            continue
        aud = (it.get("aud") or {}).get("v")
        if aud == "defect":
            st["fable_confirmed"][0] += v == "defect"
            st["fable_confirmed"][1] += 1
        elif aud:
            st["fable_rejected"][0] += v != "defect"
            st["fable_rejected"][1] += 1
            st["restorable"] += v == "defect"
        by_lib[it["lib"]]["verdicts"][it["id"]] = v
        if v != "defect":
            by_lib[it["lib"]]["dropped"].append(it["key"])
    names = {os.path.basename(lib.rstrip("/")): lib for lib, _ in pairs}
    for name, rec in by_lib.items():
        if name in names:
            seal(rec, gaps_mod._p(names[name], "sealed", "human.bin"))
            st["dropped"][name] = len(rec["dropped"])
    seal({"hash": h, "verdicts": verdicts, "notes": notes}, os.path.join(out_dir, "humana.bin"))
    with open(os.path.join(out_dir, "notas-humanas.md"), "w", encoding="utf-8") as fh:
        fh.write("\n".join(md) + "\n")
    st["groups"] = {k: dict(v) for k, v in st["groups"].items()}
    return st


PAGE = r"""<!DOCTYPE html>
<html lang="es">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
<title>Auditoría de huecos</title>
<style>
:root {
  --bg: #f6f5f1; --card: #ffffff; --ink: #1c1b19; --soft: #6b6862; --line: #e2dfd8;
  --accent: #2f5d50; --del: #b3261e; --del-bg: #fbe9e7; --ins: #1b5e20; --ins-bg: #e3f2e1;
  --mark: #fff1b8; --yes: #2e6b3f; --no: #a23b2c; --maybe: #8a6a12;
}
@media (prefers-color-scheme: dark) {
  :root {
    --bg: #171614; --card: #22211e; --ink: #ecebe6; --soft: #a19d94; --line: #37352f;
    --accent: #8fc7b3; --del: #ffb4a9; --del-bg: #4a1f1a; --ins: #a8dba3; --ins-bg: #1f3d22;
    --mark: #5a4a12; --yes: #7fc891; --no: #f09a8a; --maybe: #e3c15a;
  }
}
* { box-sizing: border-box; }
html, body { margin: 0; background: var(--bg); color: var(--ink);
  font: 16px/1.5 -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif;
  -webkit-text-size-adjust: 100%; }
header { position: sticky; top: 0; z-index: 5; background: var(--bg); border-bottom: 1px solid var(--line);
  padding: 10px 14px 8px; padding-top: calc(10px + env(safe-area-inset-top)); }
.top { display: flex; align-items: center; justify-content: space-between; gap: 10px; }
.top b { font-size: 15px; }
.top button { border: 1px solid var(--line); background: var(--card); color: var(--ink); border-radius: 999px;
  padding: 6px 12px; font-size: 14px; }
.bar { height: 5px; background: var(--line); border-radius: 3px; margin-top: 8px; overflow: hidden; }
.bar i { display: block; height: 100%; width: 0; background: var(--accent); transition: width .2s; }
main { padding: 12px 12px 190px; max-width: 720px; margin: 0 auto; }
.card { background: var(--card); border: 1px solid var(--line); border-radius: 14px; padding: 14px; margin-bottom: 12px; }
.doc { font-size: 12.5px; color: var(--soft); word-break: break-all; }
.what { margin: 6px 0 0; font-size: 14.5px; color: var(--soft); }
h2 { font-size: 12.5px; letter-spacing: .06em; text-transform: uppercase; color: var(--soft); margin: 0 0 8px; font-weight: 600; }
.txt { white-space: pre-wrap; font-family: Georgia, "Times New Roman", serif; font-size: 16.5px; line-height: 1.55; margin: 0;
  overflow-wrap: anywhere; }
.txt .dim { color: var(--soft); }
del { color: var(--del); background: var(--del-bg); padding: 1px 3px; border-radius: 4px; }
ins { color: var(--ins); background: var(--ins-bg); padding: 1px 3px; border-radius: 4px; text-decoration: none; font-weight: 700; }
mark { background: var(--mark); color: inherit; padding: 1px 3px; border-radius: 4px; }
.legend { font-size: 13px; color: var(--soft); margin: 10px 0 0; }
.q { font-size: 16px; font-weight: 600; margin: 0; }
ul.finds { margin: 0; padding-left: 18px; font-size: 15px; }
ul.finds li { margin-bottom: 6px; }
.reveal { border-left: 4px solid var(--accent); }
.reveal p { margin: 0 0 6px; font-size: 15px; }
textarea { width: 100%; min-height: 70px; border: 1px solid var(--line); border-radius: 10px; background: var(--bg);
  color: var(--ink); font: inherit; font-size: 16px; padding: 10px; }
footer { position: fixed; left: 0; right: 0; bottom: 0; background: var(--bg); border-top: 1px solid var(--line);
  padding: 10px 12px; padding-bottom: calc(10px + env(safe-area-inset-bottom)); z-index: 6; }
.inner { max-width: 720px; margin: 0 auto; }
.choices { display: grid; grid-template-columns: 1fr 1fr 1fr; gap: 8px; }
.choices button { min-height: 54px; border-radius: 12px; border: 2px solid var(--line); background: var(--card);
  color: var(--ink); font-size: 15px; font-weight: 600; padding: 6px; }
.choices button[data-v=d].on { border-color: var(--yes); color: var(--yes); }
.choices button[data-v=n].on { border-color: var(--no); color: var(--no); }
.choices button[data-v=u].on { border-color: var(--maybe); color: var(--maybe); }
.nav { display: flex; gap: 8px; margin-top: 8px; }
.nav button { flex: 1; min-height: 46px; border-radius: 12px; border: 1px solid var(--line); background: var(--card);
  color: var(--ink); font-size: 15px; }
.nav button.primary { background: var(--accent); border-color: var(--accent); color: var(--bg); font-weight: 600; }
.nav button:disabled { opacity: .4; }
table { width: 100%; border-collapse: collapse; font-size: 15px; }
td, th { text-align: left; padding: 6px 4px; border-bottom: 1px solid var(--line); }
td.num, th.num { text-align: right; font-variant-numeric: tabular-nums; }
.code { font-family: ui-monospace, Menlo, Consolas, monospace; font-size: 13px; min-height: 96px; word-break: break-all; }
.wide { width: 100%; min-height: 50px; border-radius: 12px; border: 1px solid var(--accent); background: var(--accent);
  color: var(--bg); font-size: 16px; font-weight: 600; margin-top: 10px; }
.ghost { background: var(--card); color: var(--ink); border-color: var(--line); font-weight: 500; }
.msg { font-size: 14px; color: var(--soft); min-height: 20px; margin: 8px 0 0; }
.hide { display: none !important; }
</style>
</head>
<body>
<header>
  <div class="top"><b id="count"></b><button id="toSummary" type="button">Resumen y código</button></div>
  <div class="bar"><i id="fill"></i></div>
</header>

<main id="review">
  <div class="card">
    <div class="doc" id="doc"></div>
    <p class="what" id="what"></p>
  </div>
  <div class="card">
    <h2 id="h1"></h2>
    <p class="txt" id="passage"></p>
    <p class="legend" id="legend"></p>
  </div>
  <div class="card" id="anchorCard">
    <h2 id="h2"></h2>
    <p class="txt" id="anchor"></p>
  </div>
  <div class="card hide" id="findsCard">
    <h2>Lo que dijeron los revisores</h2>
    <ul class="finds" id="finds"></ul>
  </div>
  <div class="card"><p class="q" id="question"></p></div>
  <div class="card reveal hide" id="reveal">
    <h2>Lo que dijo el auditor (Fable)</h2>
    <p id="audV"></p>
    <p id="audWhy"></p>
  </div>
  <div class="card hide" id="noteCard">
    <h2>Nota, si quieres</h2>
    <textarea id="note" placeholder="Por qué dudas, qué falla en el hueco…"></textarea>
  </div>
</main>

<main id="summary" class="hide">
  <div class="card">
    <h2>Cómo vas</h2>
    <table id="table"></table>
  </div>
  <div class="card">
    <h2>Código para pegar en el chat</h2>
    <textarea class="code" id="code" readonly></textarea>
    <button class="wide" id="copy" type="button">Copiar código</button>
    <p class="msg" id="copyMsg"></p>
    <p class="legend">Pégalo tal cual en la conversación con Claude. Vale aunque no hayas terminado: lo que falte se queda sin revisar.</p>
  </div>
  <div class="card">
    <h2>Recuperar lo que llevabas</h2>
    <textarea class="code" id="restore" placeholder="Pega aquí un código anterior"></textarea>
    <button class="wide ghost" id="doRestore" type="button">Recuperar</button>
    <p class="msg" id="restoreMsg"></p>
  </div>
  <button class="wide" id="back" type="button">Seguir revisando</button>
</main>

<footer id="foot">
  <div class="inner">
    <div class="choices">
      <button type="button" data-v="d" id="bd"></button>
      <button type="button" data-v="n" id="bn"></button>
      <button type="button" data-v="u" id="bu">Dudoso</button>
    </div>
    <div class="nav">
      <button type="button" id="prev">← Anterior</button>
      <button type="button" id="next" class="primary">Siguiente →</button>
    </div>
  </div>
</footer>

<script>
(function () {
  "use strict";
  var DATA = JSON.parse(new TextDecoder().decode(Uint8Array.from(atob("__DATA__"), function (c) { return c.charCodeAt(0); })));
  var ITEMS = DATA.items, N = ITEMS.length, KEY = "ptd-auditoria-" + DATA.hash;
  var state = { i: 0, v: {}, n: {} };
  var $ = function (id) { return document.getElementById(id); };
  var GROUPS = { rechazado: "Retirados por el auditor", control: "Controles señalados siempre",
                 azulsa: "Contrato azulsa", resto: "Resto de huecos" };

  function load() {
    try {
      var raw = window.localStorage.getItem(KEY);
      if (raw) { var s = JSON.parse(raw); state.i = Math.min(s.i || 0, N - 1); state.v = s.v || {}; state.n = s.n || {}; }
    } catch (e) {}
  }
  function save() { try { window.localStorage.setItem(KEY, JSON.stringify(state)); } catch (e) {} }

  function b64url(str) {
    var bytes = new TextEncoder().encode(str), bin = "";
    for (var k = 0; k < bytes.length; k++) bin += String.fromCharCode(bytes[k]);
    return btoa(bin).replace(/\+/g, "-").replace(/\//g, "_").replace(/=+$/, "");
  }
  function unb64url(s) {
    s = s.replace(/-/g, "+").replace(/_/g, "/");
    while (s.length % 4) s += "=";
    return new TextDecoder().decode(Uint8Array.from(atob(s), function (c) { return c.charCodeAt(0); }));
  }
  function code() {
    var v = "", notes = {}, any = false;
    for (var k = 0; k < N; k++) {
      v += state.v[k] || "-";
      if (state.n[k] && state.n[k].trim()) { notes[k] = state.n[k].trim(); any = true; }
    }
    return "PTDAUD1." + DATA.hash + "." + v + (any ? "." + b64url(JSON.stringify(notes)) : "");
  }
  function restore(text) {
    var parts = text.replace(/\s+/g, "").split(".");
    if (parts.length < 3 || parts[0] !== "PTDAUD1") return "Eso no parece un código de esta página.";
    if (parts[1] !== DATA.hash) return "El código es de otra versión de la página.";
    if (parts[2].length !== N || /[^dnu-]/.test(parts[2])) return "El código está incompleto.";
    var v = {}, n = {};
    for (var k = 0; k < N; k++) if (parts[2][k] !== "-") v[k] = parts[2][k];
    if (parts[3]) { try { var o = JSON.parse(unb64url(parts[3])); for (var q in o) n[+q] = String(o[q]); } catch (e) { return "No he podido leer las notas del código."; } }
    state.v = v; state.n = n;
    var first = 0; while (first < N - 1 && v[first]) first++;
    state.i = first; save();
    return "";
  }

  function span(tag, text, cls) { var e = document.createElement(tag); e.textContent = text; if (cls) e.className = cls; return e; }
  function fill(el, parts) { el.textContent = ""; parts.forEach(function (p) { if (p) el.appendChild(p); }); }
  function answered() { var c = 0; for (var k = 0; k < N; k++) if (state.v[k]) c++; return c; }

  function render() {
    var it = ITEMS[state.i], gap = it.kind === "gap", v = state.v[state.i];
    $("count").textContent = "Tarjeta " + (state.i + 1) + " de " + N + " · " + answered() + " hechas";
    $("fill").style.width = (100 * answered() / N) + "%";
    $("doc").textContent = it.doc;
    $("what").textContent = it.what;
    $("what").classList.toggle("hide", !it.what);
    $("h1").textContent = gap ? "Pasaje que se editaría" : "Pasaje sin editar";
    fill($("passage"), gap
      ? [span("span", it.pre, "dim"), span("del", it.orig), document.createTextNode(" "), span("ins", it.new), span("span", it.post, "dim")]
      : [span("span", it.pre, "dim"), span("mark", it.orig), span("span", it.post, "dim")]);
    $("legend").textContent = gap ? "Tachado: lo que dice el contrato. En verde: lo que se plantaría en su lugar."
                                  : "Resaltado: lo que los revisores señalan aunque nadie lo ha tocado.";
    var hasAnchor = !!it.ahit;
    $("anchorCard").classList.toggle("hide", !hasAnchor);
    if (hasAnchor) {
      $("h2").textContent = "El otro pasaje, que no se toca" + (it.dist ? " · a " + it.dist.toLocaleString("es-ES") + " caracteres" : "");
      fill($("anchor"), [span("span", it.apre, "dim"), span("mark", it.ahit), span("span", it.apost, "dim")]);
    }
    $("findsCard").classList.toggle("hide", !it.finds.length);
    fill($("finds"), it.finds.map(function (f) { return span("li", f); }));
    $("question").textContent = gap
      ? "Con ese cambio, ¿el contrato se contradice de forma que un revisor cuidadoso debería señalarlo?"
      : "¿Hay aquí un defecto real del contrato original?";
    $("bd").textContent = gap ? "Sí, es defecto" : "Sí, lo hay";
    $("bn").textContent = gap ? "No es defecto" : "No lo hay";
    Array.prototype.forEach.call(document.querySelectorAll(".choices button"), function (b) {
      b.classList.toggle("on", b.getAttribute("data-v") === v);
    });
    var show = !!v && !!it.aud;
    $("reveal").classList.toggle("hide", !show);
    if (show) {
      $("audV").textContent = { defect: "Es defecto.", not_defect: "No es defecto.", unsure: "Dudoso." }[it.aud.v] || "";
      $("audWhy").textContent = it.aud.why || "";
    }
    $("noteCard").classList.toggle("hide", !v);
    $("note").value = state.n[state.i] || "";
    $("prev").disabled = state.i === 0;
    $("next").textContent = state.i === N - 1 ? "Terminar" : (v ? "Siguiente →" : "Saltar →");
  }

  function summary() {
    var by = {}, order = [];
    ITEMS.forEach(function (it, k) {
      if (!by[it.group]) { by[it.group] = { n: 0, d: 0, no: 0, u: 0 }; order.push(it.group); }
      var g = by[it.group], v = state.v[k]; g.n++;
      if (v === "d") g.d++; else if (v === "n") g.no++; else if (v === "u") g.u++;
    });
    var t = $("table"); t.textContent = "";
    var head = document.createElement("tr");
    ["", "Hechas", "Sí", "No", "Dudoso"].forEach(function (h, k) { var c = span("th", h); if (k) c.className = "num"; head.appendChild(c); });
    t.appendChild(head);
    order.forEach(function (name) {
      var g = by[name], tr = document.createElement("tr");
      [GROUPS[name] || name, (g.d + g.no + g.u) + " de " + g.n, g.d, g.no, g.u].forEach(function (x, k) {
        var c = span("td", String(x)); if (k) c.className = "num"; tr.appendChild(c);
      });
      t.appendChild(tr);
    });
    $("code").value = code();
    $("copyMsg").textContent = ""; $("restoreMsg").textContent = "";
  }
  function view(which) {
    var s = which === "summary";
    $("review").classList.toggle("hide", s); $("foot").classList.toggle("hide", s);
    $("summary").classList.toggle("hide", !s); $("toSummary").classList.toggle("hide", s);
    if (s) summary(); else render();
    window.scrollTo(0, 0);
  }

  Array.prototype.forEach.call(document.querySelectorAll(".choices button"), function (b) {
    b.addEventListener("click", function () {
      var v = b.getAttribute("data-v");
      if (state.v[state.i] === v) delete state.v[state.i]; else state.v[state.i] = v;
      save(); render();
    });
  });
  $("note").addEventListener("input", function () { state.n[state.i] = $("note").value; save(); });
  $("prev").addEventListener("click", function () { if (state.i > 0) { state.i--; save(); render(); window.scrollTo(0, 0); } });
  $("next").addEventListener("click", function () {
    if (state.i < N - 1) { state.i++; save(); render(); window.scrollTo(0, 0); } else view("summary");
  });
  $("toSummary").addEventListener("click", function () { view("summary"); });
  $("back").addEventListener("click", function () { view("review"); });
  $("copy").addEventListener("click", function () {
    var el = $("code"), done = function (ok) {
      $("copyMsg").textContent = ok ? "Copiado. Pégalo en el chat." : "No he podido copiarlo solo: mantén pulsado el código y copia.";
    };
    el.focus(); el.select(); try { el.setSelectionRange(0, el.value.length); } catch (e) {}
    if (navigator.clipboard && navigator.clipboard.writeText) {
      navigator.clipboard.writeText(el.value).then(function () { done(true); }, function () {
        var ok = false; try { ok = document.execCommand("copy"); } catch (e) {} done(ok);
      });
    } else { var ok = false; try { ok = document.execCommand("copy"); } catch (e) {} done(ok); }
  });
  $("doRestore").addEventListener("click", function () {
    var err = restore($("restore").value);
    if (!err) { $("restore").value = ""; summary(); }
    $("restoreMsg").textContent = err || "Recuperado. Pulsa «Seguir revisando».";
  });

  load();
  if (N) view("review"); else { document.body.textContent = "No hay nada que auditar."; }
})();
</script>
</body>
</html>
"""
