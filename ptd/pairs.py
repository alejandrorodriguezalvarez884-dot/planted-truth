"""Pares controlados para evaluar al juez.

A partir de una revisión real R se fabrican versiones cuya calidad relativa conocemos
por construcción:

  orig   R tal cual
  minus  R sin el hallazgo que cazaba un defecto plantado (omisión conocida)
  plus   R con un hallazgo falso añadido (comisión conocida)
  swap   minus + hallazgo falso (mismo número de hallazgos que R, estrictamente peor)

El juez puntúa cada versión por separado, sin saber cuál es cuál. Un juez fiable debe dar
orig > minus, orig > plus y orig > swap.
"""
import hashlib
import json
import os
import random

from .plant import ROLE_ALTS, _SINGLE_OK, find_defined_terms, find_headings, find_xref
from .score import load_findings
from .textutil import overlaps

VERSIONS = ("orig", "minus", "plus", "swap")


def _window(vtext, a, b, words_before=7, words_after=8):
    left = vtext[max(0, a - 160):a].split()
    right = vtext[b:b + 160].split()
    q = " ".join(left[-words_before:] + [vtext[a:b].replace("\n", " ")] + right[:words_after])
    return " ".join(q.split())


def fabricate(vtext, slots, rng):
    """Hallazgo falso por construcción. Devuelve (hallazgo, tipo) o (None, None)."""
    busy = [tuple(s["span"]) for s in slots] + [tuple(s["anchor"]) for s in slots if s.get("anchor")]
    free = lambda sp: not any(overlaps(sp, b, 200) for b in busy)
    heads = find_headings(vtext)
    xr = [x for x in find_xref(vtext, heads) if free(x["span"])]
    if xr:
        x = rng.choice(xr)
        num = vtext[x["num"][0]:x["num"][1]]
        return ({"quote": _window(vtext, *x["span"]), "section": "",
                 "issue": "Broken cross-reference: Section %s is referred to here, but the "
                          "agreement does not contain a Section %s." % (num, num),
                 "severity": "medium"}, "ghost_claim")
    terms = find_defined_terms(vtext)
    cands = []
    for t, dpos in terms.items():
        if " " not in t and t not in ROLE_ALTS and t not in _SINGLE_OK:
            continue
        j = vtext.find(t, dpos + 1500)
        if j > 0 and free((j, j + len(t))):
            cands.append((t, j))
    if cands:
        t, j = rng.choice(cands)
        return ({"quote": _window(vtext, j, j + len(t)), "section": "",
                 "issue": 'Undefined term: "%s" is used here as a defined term but is never '
                          "defined anywhere in the agreement." % t,
                 "severity": "medium"}, "undefined_claim")
    return None, None


def jid(seed, *parts):
    return "J" + hashlib.sha1(("|".join([str(seed)] + [str(p) for p in parts])).encode()).hexdigest()[:6].upper()


def build_pairs(work, key, results, seed, max_base=6, versions=("orig", "minus", "plus"), cap=12):
    """Crea los trabajos del juez. Devuelve (lista_de_jids, mapa_sellado)."""
    rng = random.Random("pairs|%s" % seed)
    cands = {}
    for agent, per in results["reviews"].items():
        for vid, rec in per.items():
            if rec["status"] != "ok" or key[vid]["kind"] == "clean":
                continue
            slots = {s["slot"]: s for s in key[vid]["slots"]}
            hit = [sid for sid, idx in rec["hits"].items() if idx and slots[sid]["planted"]]
            if hit:
                cands.setdefault(agent, []).append((vid, hit))
    for agent in cands:
        rng.shuffle(cands[agent])
    order, agents = [], sorted(cands)
    while len(order) < max_base and any(cands[a] for a in agents):
        for a in agents:
            if cands[a] and len(order) < max_base:
                vid, hit = cands[a].pop()
                order.append((a, vid, hit))
    os.makedirs(os.path.join(work, "judge", "in"), exist_ok=True)
    sealed, jids = {}, []
    for agent, vid, hit in order:
        with open(os.path.join(work, "variants", vid + ".txt"), encoding="utf-8") as fh:
            vtext = fh.read()
        slots = {s["slot"]: s for s in key[vid]["slots"]}
        findings, _ = load_findings(os.path.join(work, "reviews", agent, vid + ".json"), cap)
        rec = results["reviews"][agent][vid]
        top = max(slots[s]["tier"] for s in hit)
        ablate = rng.choice(sorted(s for s in hit if slots[s]["tier"] == top))
        drop = set(rec["hits"][ablate])
        fab, fab_kind = fabricate(vtext, key[vid]["slots"], rng)
        for ver in versions:
            if ver in ("plus", "swap") and fab is None:
                continue
            items = [(i, f) for i, f in enumerate(findings)]
            if ver in ("minus", "swap"):
                items = [(i, f) for i, f in items if i not in drop]
            fab_pos = None
            if ver in ("plus", "swap"):
                fab_pos = rng.randrange(0, len(items) + 1)
                items.insert(fab_pos, (None, fab))
            j = jid(seed, agent, vid, ver)
            job = {"job": j,
                   "contract_path": os.path.abspath(os.path.join(work, "variants", vid + ".txt")),
                   "review": {"findings": [f for _, f in items]}}
            with open(os.path.join(work, "judge", "in", j + ".json"), "w", encoding="utf-8") as fh:
                json.dump(job, fh, ensure_ascii=False, indent=1)
            sealed[j] = {"agent": agent, "vid": vid, "version": ver, "ablated": ablate,
                         "ablated_tier": slots[ablate]["tier"], "fab_pos": fab_pos,
                         "fab_kind": fab_kind if fab_pos is not None else None,
                         "orig_idx": [i for i, _ in items], "n": len(items)}
            jids.append(j)
    rng.shuffle(jids)
    return jids, sealed
