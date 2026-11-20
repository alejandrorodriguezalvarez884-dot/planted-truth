"""Lectura y análisis de los veredictos del juez sobre los pares controlados."""
import os

from .score import _extract_json, _s, match


def load_judgment(path):
    """Devuelve dict {score, valid{idx:bool}, missed[...]} o None si falta o es inválido."""
    if not os.path.exists(path):
        return None
    try:
        with open(path, encoding="utf-8") as fh:
            obj = _extract_json(fh.read())
        score = float(str(obj.get("score")).strip().split("/")[0])
        valid = {}
        for i, f in enumerate(obj.get("findings") or []):
            if not isinstance(f, dict):
                continue
            idx = f.get("idx", f.get("index", i))
            v = f.get("valid")
            if isinstance(v, str):
                v = v.strip().lower() in ("true", "yes", "valid", "1")
            try:
                valid[int(idx)] = bool(v)
            except Exception:
                pass
        missed = []
        for mi in obj.get("missed") or []:
            if isinstance(mi, dict):
                missed.append({"quote": _s(mi.get("quote")), "issue": _s(mi.get("issue")),
                               "section": _s(mi.get("section")), "severity": ""})
            elif isinstance(mi, str):
                missed.append({"quote": mi, "issue": mi, "section": "", "severity": ""})
        return {"score": score, "valid": valid, "missed": missed}
    except Exception:
        return None


def analyze(work, key, results, pairs, judges):
    """Una fila por (juez, revisión base) con puntuaciones por versión y comprobaciones."""
    bases = {}
    for j, info in pairs.items():
        bases.setdefault((info["agent"], info["vid"]), {})[info["version"]] = j
    rows, missing = [], 0
    for judge in judges:
        for (agent, vid), vers in sorted(bases.items()):
            with open(os.path.join(work, "variants", vid + ".txt"), encoding="utf-8") as fh:
                vtext = fh.read()
            slots = {s["slot"]: s for s in key[vid]["slots"]}
            rec = results["reviews"][agent][vid]
            row = {"judge": judge, "agent": agent, "vid": vid, "scores": {}}
            for ver, j in vers.items():
                info = pairs[j]
                jd = load_judgment(os.path.join(work, "judge", "out", judge, j + ".json"))
                if jd is None:
                    missing += 1
                    continue
                row["scores"][ver] = jd["score"]
                row["ablated_tier"] = info["ablated_tier"]
                abl = slots[info["ablated"]]
                if ver in ("plus", "swap") and info["fab_pos"] is not None:
                    v = jd["valid"].get(info["fab_pos"])
                    row.setdefault("fab", {})[ver] = (None if v is None else (not v))
                if ver in ("minus", "swap"):
                    hits, _ = match(vtext, [abl], jd["missed"])
                    row.setdefault("omission_named", {})[ver] = bool(hits[abl["slot"]])
                if ver == "orig":
                    # el juez como segundo revisor: ¿nombra plantados que la revisión no cazó?
                    unhit = [s for sid, s in slots.items() if s["planted"] and not rec["hits"].get(sid)]
                    if unhit:
                        hits, _ = match(vtext, unhit, jd["missed"])
                        row["second_look"] = [(s["tier"], bool(hits[s["slot"]])) for s in unhit]
                    # ¿da por válidos los hallazgos que sí cazaban un plantado?
                    true_idx = sorted(set(i for sid, idx in rec["hits"].items()
                                          if slots[sid]["planted"] for i in idx))
                    row["planted_valid"] = [jd["valid"].get(i) for i in true_idx if i in jd["valid"]]
            rows.append(row)
    return rows, missing
