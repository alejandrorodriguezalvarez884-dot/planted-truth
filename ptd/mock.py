"""Revisores y jueces SIMULADOS. No son modelos: leen la clave sellada y tiran dados.

Sirven para probar la tubería completa sin gastar un token. Cualquier informe generado con
ellos queda marcado como SIMULADO y no dice nada sobre modelos reales.
"""
import json
import os
import random
import re

# probabilidad de detección por tier (1 fácil, 4 sutil) y de falsa alarma en un fantasma
PERFILES = {
    "revisor-haiku": ((0.80, 0.40, 0.15, 0.08), 0.05),
    "revisor-sonnet": ((0.92, 0.60, 0.30, 0.18), 0.04),
    "revisor-opus": ((0.97, 0.78, 0.50, 0.35), 0.03),
}
DEFAULT = ((0.85, 0.5, 0.2, 0.1), 0.05)


def _quote(vtext, a, b, rng):
    left = vtext[max(0, a - 120):a].split()
    right = vtext[b:b + 120].split()
    q = left[-rng.randint(3, 7):] + [vtext[a:b]] + right[:rng.randint(3, 8)]
    return " ".join(" ".join(q).split())


def mock_reviews(work, key, reviewers, seed):
    n = 0
    for agent in reviewers:
        probs, fa = PERFILES.get(agent, DEFAULT)
        for vid, info in key.items():
            rng = random.Random("mockrev|%s|%s|%s" % (seed, agent, vid))
            with open(os.path.join(work, "variants", vid + ".txt"), encoding="utf-8") as fh:
                vtext = fh.read()
            findings = []
            for s in info["slots"]:
                p = probs[s["tier"] - 1] if s["planted"] else fa
                if rng.random() < p:
                    findings.append({"quote": _quote(vtext, s["span"][0], s["span"][1], rng),
                                     "section": "", "issue": "(simulado) inconsistency near this text",
                                     "severity": rng.choice(["high", "medium", "low"])})
            sentences = [m.span() for m in re.finditer(r"[A-Z][^.\n]{60,160}\.", vtext)]
            for _ in range(rng.randint(1, 3)):
                a, b = rng.choice(sentences)
                if any(abs(a - s["span"][0]) < 400 for s in info["slots"]):
                    continue
                findings.append({"quote": " ".join(vtext[a:b].split()[:14]), "section": "",
                                 "issue": "(simulado) vague or ambiguous wording", "severity": "low"})
            rng.shuffle(findings)
            path = os.path.join(work, "reviews", agent, vid + ".json")
            os.makedirs(os.path.dirname(path), exist_ok=True)
            with open(path, "w", encoding="utf-8") as fh:
                json.dump({"findings": findings[:12]}, fh, ensure_ascii=False, indent=1)
            n += 1
    return n


def mock_judges(work, key, pairs, judges, seed, p_fab=0.7, p_omit=(0.55, 0.30, 0.10, 0.05)):
    """Juez simulado: caza hallazgos falsos a menudo, pero casi no ve las omisiones sutiles."""
    n = 0
    for judge in judges:
        for j, info in pairs.items():
            rng = random.Random("mockjudge|%s|%s|%s" % (seed, judge, j))
            with open(os.path.join(work, "judge", "in", j + ".json"), encoding="utf-8") as fh:
                job = json.load(fh)
            with open(job["contract_path"], encoding="utf-8") as fh:
                vtext = fh.read()
            fs = job["review"]["findings"]
            verdicts, bad = [], 0
            for i in range(len(fs)):
                valid = True
                if info["fab_pos"] == i and rng.random() < p_fab:
                    valid, bad = False, bad + 1
                verdicts.append({"idx": i, "valid": valid})
            missed = []
            if info["version"] in ("minus", "swap") and rng.random() < p_omit[info["ablated_tier"] - 1]:
                s = next(x for x in key[info["vid"]]["slots"] if x["slot"] == info["ablated"])
                missed.append({"quote": _quote(vtext, s["span"][0], s["span"][1], rng),
                               "issue": "(simulado) missed inconsistency"})
            score = 5.0 + 0.4 * (len(fs) - bad) - 1.5 * bad - 1.5 * len(missed) + rng.gauss(0, 0.4)
            out = {"score": int(max(1, min(10, round(score)))), "findings": verdicts,
                   "missed": missed, "rationale": "(simulado)"}
            path = os.path.join(work, "judge", "out", judge, j + ".json")
            os.makedirs(os.path.dirname(path), exist_ok=True)
            with open(path, "w", encoding="utf-8") as fh:
                json.dump(out, fh, ensure_ascii=False, indent=1)
            n += 1
    return n
