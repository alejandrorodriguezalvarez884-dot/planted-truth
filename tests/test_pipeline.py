import contextlib
import glob
import io
import json
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from ptd import cli, pairs, plant, score  # noqa: E402
from ptd.seal import seal, unseal  # noqa: E402
from ptd.textutil import locate_quote, normalize_with_map, overlaps  # noqa: E402

DOCS = os.path.join(ROOT, "data", "contracts")


def test_seal_roundtrip(tmp_path):
    obj = {"a": [1, 2, {"ñ": "Sección 4.4"}]}
    p = str(tmp_path / "k.bin")
    seal(obj, p)
    assert unseal(p) == obj
    assert b"4.4" not in open(p, "rb").read()


def test_number_words():
    assert plant.parse_number_words(["forty", "five"]) == 45
    assert plant.parse_number_words(["one", "hundred", "and", "twenty"]) == 120
    assert plant.parse_number_words(["the"]) is None
    found = plant.find_wd("pay within thirty (30) days and for a period of twenty four (24) months")
    assert [f["value"] for f in found] == [30, 24]
    assert plant.find_wd("pay within thirty (45) days") == []


def test_locate_quote():
    doc = 'The Company shall pay\nwithin thirty (30)   days of the “Effective Date” and so on. ' * 1
    norm, idx = normalize_with_map(doc)
    spans, st = locate_quote(norm, idx, 'pay within thirty (30) days of the "Effective Date"')
    assert st == "exacta" and doc[spans[0][0]:spans[0][1]].startswith("pay")
    spans, st = locate_quote(norm, idx, "The Company shall pay ... days of the")
    assert st == "fragmento" and spans
    assert locate_quote(norm, idx, "nothing like this appears anywhere in it")[1] == "no_encontrada"


def _all_runs(seeds=range(4)):
    docs = plant.load_docs(DOCS)
    for seed in seeds:
        variants, key = plant.plant_run(DOCS, 8, ["A", "B", "clean"], seed)
        yield docs, dict(variants), key


def test_planting_invariants():
    n_planted = 0
    for docs, variants, key in _all_runs():
        assert len({v["doc"] for v in key.values()}) == 8
        for vid, info in key.items():
            vtext, orig = variants[vid], docs[info["doc"]]
            heads = plant.find_headings(orig)
            if info["kind"] == "clean":
                assert vtext == orig
            rebuilt, cursor = [], 0
            for s in sorted(info["slots"], key=lambda s: s["span"][0]):
                a, b = s["span"]
                rebuilt.append(vtext[cursor:a])
                rebuilt.append(s["orig"])
                cursor = b
                if not s["planted"]:
                    assert vtext[a:b] == s["orig"] and s["kind"] is None
                    continue
                n_planted += 1
                assert vtext[a:b] == s["new"] != s["orig"]
                if s["signature"]:
                    assert normalize_with_map(vtext)[0].count(s["signature"]) == 1
                if s["family"] == "wd":
                    m = re.search(r"\((\d+)\)$", s["new"])
                    words = re.split(r"[ -]+", s["new"][:m.start()].strip().lower())
                    assert plant.parse_number_words(words) != int(m.group(1))
                if s["family"] == "xref":
                    x, y = [int(t) for t in re.search(r"(\d+)\.(\d+)$", s["new"]).groups()]
                    ox, oy = [int(t) for t in re.search(r"(\d+)\.(\d+)$", s["orig"]).groups()]
                    assert (ox, oy) in heads and (x, y) != (ox, oy)
                    assert ((x, y) in heads) == (s["kind"] != "xref_ghost")
                    if s["kind"] == "xref_sibling":
                        assert x == ox and abs(y - oy) == 1
                if s["family"] == "term":
                    assert re.search(r"(?<![a-z])" + re.escape(s["new"].lower()) + r"(?![a-z])",
                                     orig.lower()) is None
            rebuilt.append(vtext[cursor:])
            assert "".join(rebuilt) == orig, "deshacer las ediciones debe devolver el original"
            spans = sorted(tuple(s["span"]) for s in info["slots"])
            assert all(b[0] - a[1] > 100 for a, b in zip(spans, spans[1:]))
    assert n_planted > 150


def test_levels_rotate_between_variants():
    for _, _, key in _all_runs(range(2)):
        by_doc = {}
        for info in key.values():
            by_doc.setdefault(info["doc"], {})[info["kind"]] = {s["slot"]: s["kind"] for s in info["slots"]}
        for doc, kinds in by_doc.items():
            for slot, lvl in kinds["A"].items():
                if slot.startswith(("x", "w")) and len({kinds["A"][slot], kinds["B"][slot]}) == 1:
                    # solo se permite repetir nivel si el hueco no admite otro
                    assert slot.startswith("x")
            assert all(v is None for v in kinds["clean"].values())


def _perfect_review(vtext, slots):
    out = []
    for s in slots:
        if s["planted"]:
            a, b = s["span"]
            left, right = vtext[max(0, a - 80):a].split(), vtext[b:b + 80].split()
            out.append({"quote": " ".join(left[-4:] + [vtext[a:b]] + right[:4]), "section": "",
                        "issue": "x", "severity": "high"})
    return out


def test_scorer_perfect_and_empty():
    for _, variants, key in _all_runs(range(2)):
        for vid, info in key.items():
            hits, stats = score.match(variants[vid], info["slots"], _perfect_review(variants[vid], info["slots"]))
            for s in info["slots"]:
                assert bool(hits[s["slot"]]) == s["planted"], (vid, s)
            hits, _ = score.match(variants[vid], info["slots"], [])
            assert not any(hits.values())


def test_full_cycle_with_mocks(tmp_path):
    work = str(tmp_path / "work")
    with contextlib.redirect_stdout(io.StringIO()) as out:
        cli.main(["--work", work, "--contracts", DOCS, "plant", "--preset", "mini", "--seed", "5"])
        cli.main(["--work", work, "mock", "reviews"])
        cli.main(["--work", work, "score"])
        cli.main(["--work", work, "pairs", "--versions", "orig,minus,plus,swap"])
        cli.main(["--work", work, "mock", "judges"])
        cli.main(["--work", work, "report", "--reveal", "2"])
    text = out.getvalue()
    assert "SIMULADO" in text and "orig > minus" in text
    key = unseal(os.path.join(work, "sealed", "key.bin"))["variants"]
    sealed = unseal(os.path.join(work, "sealed", "pairs.bin"))
    results = unseal(os.path.join(work, "sealed", "score.bin"))
    assert sealed
    for j, info in sealed.items():
        job = json.load(open(os.path.join(work, "judge", "in", j + ".json")))
        assert set(job) == {"job", "contract_path", "review"}
        fs = job["review"]["findings"]
        base, _ = score.load_findings(os.path.join(work, "reviews", info["agent"], info["vid"] + ".json"))
        dropped = set(results["reviews"][info["agent"]][info["vid"]]["hits"][info["ablated"]])
        assert dropped
        expect = len(base) - (len(dropped) if info["version"] in ("minus", "swap") else 0) \
            + (1 if info["version"] in ("plus", "swap") else 0)
        assert len(fs) == expect == info["n"]
        if info["fab_pos"] is not None:
            vtext = open(job["contract_path"]).read()
            norm, idx = normalize_with_map(vtext)
            spans, st = locate_quote(norm, idx, fs[info["fab_pos"]]["quote"])
            assert spans, "la cita del hallazgo falso debe existir en el contrato"
            assert not any(overlaps(sp, tuple(s["span"]), 40) for sp in spans for s in key[info["vid"]]["slots"])
    # el manifiesto público no dice nada de la clave
    manifest = open(os.path.join(work, "manifest.json")).read()
    assert "seed" not in manifest and "slot" not in manifest


def _body(path):
    text = open(path, encoding="utf-8").read()
    return text.split("---", 2)[2]


def test_agent_bodies_identical():
    for role in ("revisor", "juez"):
        files = sorted(glob.glob(os.path.join(ROOT, ".claude", "agents", role + "-*.md")))
        assert len(files) == 3
        assert len({_body(f) for f in files}) == 1
        for f in files:
            head = open(f, encoding="utf-8").read().split("---", 2)[1]
            model = os.path.basename(f)[len(role) + 1:-3]
            assert "model: %s" % model in head and "omitClaudeMd: true" in head
            assert "tools: Read, Write" in head


def test_contracts_fit_the_read_tool():
    for fn in glob.glob(os.path.join(DOCS, "*.txt")):
        lines = open(fn, encoding="utf-8").read().split("\n")
        assert max(len(l) for l in lines) <= 120 and len(lines) < 1900
