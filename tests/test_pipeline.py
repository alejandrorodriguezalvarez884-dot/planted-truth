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
from ptd.textutil import locate_quote, normalize, normalize_with_map, overlaps  # noqa: E402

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


# --------------------------------------------------------------------- sustantivos

from ptd import gaps  # noqa: E402


def test_quantity_rewrite_keeps_the_form():
    cases = {"thirty (30)": "forty-five (45)", "Six (6)": "Seven (7)", "TWENTY-FOUR (24)": "THIRTY (30)",
             "twenty four (24)": "thirty (30)", "two percent (2%)": "three percent (3%)",
             "nine thousand dollars ($9,000)": "eighteen thousand dollars ($18,000)",
             "$50,000": "$100,000", "10%": "12%", "five": "six", "30": "45"}
    for old, new in cases.items():
        assert gaps.edited(old) == new
        p = gaps.parse_value(new)
        assert p is not None and p["value"] != gaps.parse_value(old)["value"]
    # ni la unidad (cambiaría el plural), ni cifras que ya no cuadran, ni cosas que no son cifras
    for bad in ("one (1)", "thirty (45)", "Section", "one-half percent (0.5%)", ""):
        assert gaps.edited(bad) is None
    for n in (2, 19, 20, 45, 100, 365, 999, 1500, 20000, 1000000):
        assert gaps.words_to_number(gaps.number_to_words(n)) == n


def test_candidates_from_proposals():
    text = ("1.1 The Term of this Agreement shall be five (5) years from the Effective Date.\n" +
            "Filler sentence that says nothing of note. " * 20 +
            "\n8.1 Renewal. After the initial five (5) year Term the parties may renew.\n" +
            "9.1 Notices shall be given within thirty (30) days of the event.\n")
    ok = {"quote": "After the initial five (5) year Term the parties may renew",
          "value": "five (5)", "anchor": "The Term of this Agreement shall be five (5) years", "what": "term"}
    near = {"quote": "Notices shall be given within thirty (30) days of the event", "value": "thirty (30)",
            "anchor": "After the initial five (5) year Term the parties may renew", "what": "x"}
    lost = dict(ok, quote="this sentence is not in the contract at all, nowhere")
    wrong = dict(ok, value="seven (7)")
    cands, why = gaps.candidates("d", text, [ok, near, lost, wrong, ok])
    assert len(cands) == 1 and sum(why.values()) == 4
    c = cands[0]
    assert text[c["span"][0]:c["span"][1]] == "five (5)" == c["orig"] and c["new"] == "six (6)"
    assert text[c["anchor"][0]:c["anchor"][1]].startswith("The Term") and c["dist"] >= gaps.MIN_DIST


def _sub_runs(tmp_path):
    lib = str(tmp_path / "library")
    gaps.mock_library(lib, plant.load_docs(DOCS))
    library, stats = gaps.load_library(lib)
    assert stats["mock"] and stats["accepted"] > 10
    docs = plant.load_docs(DOCS)
    for seed in range(4):
        variants, key = plant.plant_run(DOCS, 8, ["A", "B", "clean"], seed, library=library)
        yield docs, dict(variants), key


def test_substantive_planting_invariants(tmp_path):
    n_sub = n_off = 0
    for docs, variants, key in _sub_runs(tmp_path):
        assert key
        by_doc = {}
        for vid, info in key.items():
            vtext, orig = variants[vid], docs[info["doc"]]
            subs = [s for s in info["slots"] if s["family"] == "sub"]
            assert subs, "con biblioteca, todo contrato elegido lleva sustantivos"
            by_doc.setdefault(info["doc"], {})[info["kind"]] = {s["slot"]: s["planted"] for s in subs}
            rebuilt, cursor = [], 0
            for s in sorted(info["slots"], key=lambda s: s["span"][0]):
                rebuilt += [vtext[cursor:s["span"][0]], s["orig"]]
                cursor = s["span"][1]
            assert "".join(rebuilt) + vtext[cursor:] == orig
            for s in subs:
                a0, a1 = s["anchor"]
                assert " ".join(vtext[a0:a1].split()) == s["anchor_context"]
                assert vtext[a0:a1] in orig, "el ancla no se toca"
                assert not any(overlaps((a0, a1), tuple(o["span"])) for o in info["slots"])
                if not s["planted"]:
                    n_off += 1
                    continue
                n_sub += 1
                assert s["tier"] == 4 and s["kind"] in ("sub_near", "sub_far")
                assert (s["kind"] == "sub_near") == (s["dist"] < plant.SUB_NEAR)
                old, new = gaps.parse_value(s["orig"]), gaps.parse_value(s["new"])
                assert new is not None and new["value"] != old["value"], "coherente por sí sola"
        for doc, kinds in by_doc.items():
            if len(kinds["A"]) >= 3:
                assert sum(kinds["A"].values()) == len(kinds["A"]) - 1
                assert kinds["A"] != kinds["B"], "el control sustantivo rota entre variantes"
            assert not any(kinds["clean"].values())
    assert n_sub > 40 and n_off > 20


def test_scorer_credits_the_anchor_only_with_the_planted_value(tmp_path):
    for docs, variants, key in _sub_runs(tmp_path):
        for vid, info in key.items():
            vtext = variants[vid]
            hits, _ = score.match(vtext, info["slots"], _perfect_review(vtext, info["slots"]))
            for s in info["slots"]:
                assert bool(hits[s["slot"]]) == s["planted"], (vid, s)
            for s in info["slots"]:
                if s["family"] != "sub" or not s["planted"]:
                    continue
                a0, a1 = s["anchor"]
                quote = gaps._window(vtext, a0, a1)  # el ancla simulada es solo la cifra
                by_anchor = {"quote": quote, "section": "", "severity": "high",
                             "issue": "This conflicts with the %s stated elsewhere." % s["new"]}
                assert score.match(vtext, [s], [by_anchor])[0][s["slot"]] == [0]
                vague = dict(by_anchor, issue="This sentence is ambiguous.")
                assert score.match(vtext, [s], [vague])[0][s["slot"]] == []
        break


def test_full_cycle_with_substantive_mocks(tmp_path):
    work, lib = str(tmp_path / "work"), str(tmp_path / "library")
    base = ["--work", work, "--library", lib, "--contracts", DOCS]
    with contextlib.redirect_stdout(io.StringIO()) as out:
        cli.main(base + ["mock", "gaps"])
        cli.main(base + ["gaps", "status"])
        cli.main(base + ["plant", "--preset", "mini", "--seed", "5"])
        cli.main(base + ["mock", "reviews"])
        cli.main(base + ["score"])
        cli.main(base + ["pairs", "--versions", "orig,minus,plus,swap"])
        cli.main(base + ["mock", "judges"])
        cli.main(base + ["report", "--reveal", "2"])
    text = out.getvalue()
    assert "Nivel 4" in text and "Biblioteca de huecos sustantivos SIMULADA" in text
    assert "El ancla, a" in text
    sealed = unseal(os.path.join(work, "sealed", "pairs.bin"))
    assert any(info["ablated_tier"] == 4 for info in sealed.values())
    # sin biblioteca o con --no-sub, la tanda es la formal de siempre
    with contextlib.redirect_stdout(io.StringIO()) as out:
        cli.main(base + ["plant", "--preset", "mini", "--seed", "5", "--no-sub", "--force"])
    key = unseal(os.path.join(work, "sealed", "key.bin"))["variants"]
    plain = dict(plant.plant_run(DOCS, 3, ["A"], 5)[0])
    assert not any(s["family"] == "sub" for v in key.values() for s in v["slots"])
    assert {v: open(os.path.join(work, "variants", v + ".txt")).read() for v in key} == plain


def test_gap_jobs_and_validation_flow(tmp_path):
    lib = str(tmp_path / "library")
    docs = plant.load_docs(DOCS)
    jobs = gaps.propose_jobs(lib, docs, DOCS)
    assert len(jobs) == len(docs) and all(j["agent"] == "proponente" for j in jobs)
    os.chdir(ROOT)
    inline = gaps.propose_jobs(lib, docs, DOCS, inline=True)
    assert inline[0]["agent"] == "general-purpose" and inline[0]["model"] == "opus"
    assert inline[0]["prompt"].endswith(jobs[0]["prompt"]) and "proponente.md" in inline[0]["prompt"]
    # un proponente de pega: propone un par de cifras iguales por contrato
    os.makedirs(os.path.join(lib, "proposals"))
    for doc, text in docs.items():
        d = gaps.decoys(doc, text, [], __import__("random").Random(doc), n=3)
        pairs_ = [{"quote": g["passage"], "value": " ".join(g["orig"].split()),
                   "anchor": g["anchor_text"], "what": "x"} for g in d]
        json.dump({"pairs": pairs_}, open(os.path.join(lib, "proposals", doc + ".json"), "w"))
    st = gaps.ingest(lib, docs, DOCS)
    assert st["editable"] >= 5 and st["decoys"] >= 5 and st["docs_pending"] == 0
    cands = unseal(os.path.join(lib, "sealed", "cands.bin"))
    vjobs = gaps.validate_jobs(lib)
    assert len(vjobs) == 2 * sum(bool(c["items"]) for c in cands.values())
    job = json.load(open(vjobs[0]["prompt"].split("\n")[0].split(": ", 1)[1]))
    assert set(job) == {"contract_path", "items"}
    assert all(set(it) == {"id", "passage", "value", "new_value", "anchor"} for it in job["items"]), \
        "el validador no debe poder distinguir un señuelo de una propuesta"
    # validadores de pega: uno acepta todo, el otro solo las propuestas reales
    for v in gaps.VALIDATORS:
        os.makedirs(os.path.join(lib, "validate", "out", v))
        for doc, info in cands.items():
            items = [{"id": c["id"], "verdict": "linked" if (v == gaps.VALIDATORS[0] or not c["decoy"])
                      else "independent"} for c in info["items"]]
            json.dump({"items": items}, open(os.path.join(lib, "validate", "out", v, doc + ".json"), "w"))
    assert gaps.validate_jobs(lib, pending=True) == []
    st = gaps.accept(lib)
    assert st["accepted"] == st["candidates"] and st["decoys_accepted"] == 0
    assert st["by_validator"][gaps.VALIDATORS[0]]["decoy"][0] == st["decoys"] > 0
    library, _ = gaps.load_library(lib)
    assert plant.plant_run(DOCS, 3, ["A"], 1, library=library)[0]
    text, n, tot = gaps.audit(lib, 3)
    assert n == 3 and tot == st["accepted"] and text.count("[ ] sí") == 3


def test_validator_bodies_identical():
    files = sorted(glob.glob(os.path.join(ROOT, ".claude", "agents", "validador-*.md")))
    assert len(files) == 2 and len({_body(f) for f in files}) == 1
    for f in files + [os.path.join(ROOT, ".claude", "agents", "proponente.md")]:
        head = open(f, encoding="utf-8").read().split("---", 2)[1]
        assert "omitClaudeMd: true" in head and "tools: Read, Write" in head


def test_audit_removes_what_the_auditor_rejects(tmp_path):
    lib, work = str(tmp_path / "library"), str(tmp_path / "work")
    docs = plant.load_docs(DOCS)
    os.makedirs(os.path.join(lib, "proposals"))
    for doc, text in docs.items():
        d = gaps.decoys(doc, text, [], __import__("random").Random(doc), n=3)
        json.dump({"pairs": [{"quote": g["passage"], "value": " ".join(g["orig"].split()),
                              "anchor": g["anchor_text"], "what": "x"} for g in d]},
                  open(os.path.join(lib, "proposals", doc + ".json"), "w"))
    gaps.ingest(lib, docs, DOCS)
    cands = unseal(os.path.join(lib, "sealed", "cands.bin"))
    for v in gaps.VALIDATORS:
        os.makedirs(os.path.join(lib, "validate", "out", v))
        for doc, info in cands.items():
            json.dump({"items": [{"id": c["id"], "verdict": "independent" if c["decoy"] else "linked"}
                                 for c in info["items"]]},
                      open(os.path.join(lib, "validate", "out", v, doc + ".json"), "w"))
    before = gaps.accept(lib)["accepted"]
    jobs = gaps.audit_jobs(lib)
    assert jobs and all(j["agent"] == "auditor" for j in jobs)
    assert all("/validate/in/" in j["prompt"] and "/audit/out/" in j["prompt"] for j in jobs), \
        "el auditor ve la misma lista ciega que los validadores"
    # una tanda plantada antes de auditar, para comprobar que el análisis conjunto retira lo rechazado
    with contextlib.redirect_stdout(io.StringIO()):
        base = ["--work", work, "--library", lib, "--contracts", DOCS]
        cli.main(base + ["plant", "--preset", "mini", "--docs", "8", "--kinds", "A,B", "--seed", "3"])
        cli.main(base + ["mock", "reviews"])
        cli.main(base + ["score"])
    # auditor de pega: rechaza el primer hueco real de cada contrato y un señuelo le parece defecto
    os.makedirs(os.path.join(lib, "audit", "out"))
    n_rej = 0
    for doc, info in cands.items():
        real = [c["id"] for c in info["items"] if not c["decoy"]]
        items = []
        for c in info["items"]:
            bad = real and c["id"] == real[0]
            items.append({"id": c["id"], "verdict": "not_defect" if bad else "defect", "why": "porque sí"})
        n_rej += bool(real)
        json.dump({"items": items}, open(os.path.join(lib, "audit", "out", doc + ".json"), "w"))
    assert gaps.audit_jobs(lib, pending=True) == []
    st = gaps.apply_audit(lib)
    assert st["rejected"] == n_rej > 0 and st["confirmed"] == before - n_rej
    assert st["decoys_flagged"] == st["decoys"] > 0
    library, stats = gaps.load_library(lib)
    assert sum(len(d["gaps"]) for d in library.values()) == before - n_rej == stats["accepted"]
    assert unseal(os.path.join(lib, "sealed", "gaps-preaudit.bin"))["docs"]
    assert open(os.path.join(lib, "audit-rechazados.md"), encoding="utf-8").read().count("Motivo del auditor") == n_rej
    assert gaps.apply_audit(lib)["rejected"] == n_rej, "aplicarla dos veces da lo mismo"
    dropped = gaps.audit_dropped(lib)
    assert len(dropped) == n_rej
    from ptd import pool
    _, _, _, removed = pool.load([work], dropped)
    all_obs = pool.load([work])[0]
    assert removed > 0 and len(pool.load([work], dropped)[0]) == len(all_obs) - removed
    body = open(os.path.join(ROOT, ".claude", "agents", "auditor.md"), encoding="utf-8").read()
    assert "model: fable" in body and "new_value" in body


def test_reviewers_with_a_higher_cap_differ_only_in_the_cap():
    for m in ("haiku", "sonnet", "opus"):
        a = _body(os.path.join(ROOT, ".claude", "agents", "revisor-%s.md" % m))
        b = _body(os.path.join(ROOT, ".claude", "agents", "revisor30-%s.md" % m))
        assert a.replace("At most 12 findings", "At most 30 findings") == b != a
        head = open(os.path.join(ROOT, ".claude", "agents", "revisor30-%s.md" % m), encoding="utf-8").read().split("---", 2)[1]
        assert "model: %s" % m in head and "omitClaudeMd: true" in head and "tools: Read, Write" in head
        assert "maxTurns: 12" in head, "todo lo demás igual que el revisor original"


def test_recap_and_compare(tmp_path):
    work, work30 = str(tmp_path / "work"), str(tmp_path / "work30")
    with contextlib.redirect_stdout(io.StringIO()) as out:
        cli.main(["--work", work, "--contracts", DOCS, "plant", "--preset", "mini", "--seed", "5", "--no-sub"])
        cli.main(["--work", work, "mock", "reviews"])
        cli.main(["--work", work, "score"])
        vids = sorted(unseal(os.path.join(work, "sealed", "key.bin"))["variants"])
        cli.main(["--work", work30, "recap", "--from", work, "--variants", ",".join(vids[:2])])
        m = json.load(open(os.path.join(work30, "manifest.json")))
        assert m["max_findings"] == 30 and len(m["variants"]) == 2
        assert m["reviewers"] == ["revisor30-haiku", "revisor30-sonnet", "revisor30-opus"]
        for v in m["variants"]:
            assert open(v["path"]).read() == open(os.path.join(work, "variants", v["id"] + ".txt")).read()
        cli.main(["--work", work30, "mock", "reviews"])
        cli.main(["--work", work30, "compare", "--base", work, "--other", work30])
    text = out.getvalue()
    assert "Mismas variantes, dos instrumentos" in text and "2 variantes de 2 contratos" in text
    # el tope se aplica al puntuar: con tope 1 solo cuenta el primer hallazgo
    path = os.path.join(work30, "reviews", "revisor30-opus", vids[0] + ".json")
    assert len(score.load_findings(path, 1)[0]) <= 1 <= len(score.load_findings(path, 30)[0])


def test_reliability_across_passes(tmp_path):
    work = str(tmp_path / "work")
    with contextlib.redirect_stdout(io.StringIO()) as out:
        cli.main(["--work", work, "--contracts", DOCS, "plant", "--preset", "mini", "--seed", "5", "--no-sub"])
        cli.main(["--work", work, "mock", "reviews"])
        cli.main(["--work", work, "score"])
        for tag in ("r2", "r3"):
            w = str(tmp_path / ("work-" + tag))
            cli.main(["--work", w, "recap", "--from", work, "--max-findings", "12", "--tag", tag,
                      "--reviewers", "revisor-haiku,revisor-sonnet,revisor-opus"])
            m = json.load(open(os.path.join(w, "manifest.json")))
            assert m["run_id"].endswith("-" + tag) and m["max_findings"] == 12
            shutil = __import__("shutil")
            # misma pasada copiada: la fiabilidad tiene que salir perfecta
            shutil.rmtree(os.path.join(w, "reviews"))
            shutil.copytree(os.path.join(work, "reviews"), os.path.join(w, "reviews"))
        cli.main(["reliability", work, str(tmp_path / "work-r2"), str(tmp_path / "work-r3")])
    text = out.getvalue()
    assert "Fiabilidad entre pasadas" in text and "hasta 3 pasadas" in text
    rows = [l for l in text.split("## Defectos plantados")[1].split("##")[0].split("\n") if l.startswith("| haiku")]
    cells = [c.strip() for c in rows[0].split("|")]
    assert cells[5] == "0", "con pasadas idénticas ninguna celda puede salir 'a veces'"
    cost = [l for l in text.split("## Lo que hay que leer")[1].split("##")[0].split("\n") if l.startswith("| haiku")]
    c = [x.strip() for x in cost[0].split("|")]
    assert c[2] == c[4] and c[3] == c[5], "con pasadas idénticas la unión no añade hallazgos"


def test_human_audit_page_and_code(tmp_path):
    import base64
    from ptd import humana
    lib, out = str(tmp_path / "library"), str(tmp_path / "auditoria")
    with contextlib.redirect_stdout(io.StringIO()) as buf:
        cli.main(["--library", lib, "--contracts", DOCS, "mock", "gaps"])
        cli.main(["humana", "build", "--pairs", "%s=%s" % (lib, DOCS), "--out", out])
    html = open(os.path.join(out, "index.html"), encoding="utf-8").read()
    blob = html.split('atob("')[1].split('"')[0]
    data = json.loads(base64.b64decode(blob).decode("utf-8"))
    index = unseal(os.path.join(out, "items.bin"))
    n = len(data["items"])
    assert n == len(index["items"]) > 0 and data["hash"] == index["hash"]
    assert all("key" not in it for it in data["items"]), "la página no necesita la clave de emparejado"
    first = data["items"][0]
    assert first["orig"] and first["new"] and first["ahit"] and first["pre"], "cifra, edición, ancla y contexto"
    assert first["ahit"] not in html and first["pre"][-40:] not in html, "la clave no va en claro en el HTML"
    notes = base64.urlsafe_b64encode(json.dumps({"0": "no liga: ñ"}).encode("utf-8")).decode().rstrip("=")
    code = "%s.%s.n%s-.%s" % (humana.PREFIX, data["hash"], "d" * (n - 2), notes)
    assert gaps.audit_dropped(lib) == set()
    with contextlib.redirect_stdout(io.StringIO()) as buf:
        cli.main(["humana", "apply", "--pairs", "%s=%s" % (lib, DOCS), "--out", out, "--code", code])
    assert "%d de %d tarjetas contestadas, 1 con nota" % (n - 1, n) in buf.getvalue()
    assert gaps.audit_dropped(lib) == {tuple(index["items"][0]["key"])}, "lo que la persona rechaza deja de contar"
    assert "no liga: ñ" in open(os.path.join(out, "notas-humanas.md"), encoding="utf-8").read()
    for bad in ("XX.%s.%s" % (data["hash"], "d" * n), "%s.00000000.%s" % (humana.PREFIX, "d" * n),
                "%s.%s.%s" % (humana.PREFIX, data["hash"], "d" * (n - 1))):
        try:
            humana.parse(bad) and humana.apply(bad, out, [(lib, DOCS)])
            assert False, "tenía que rechazar el código"
        except ValueError:
            pass


def test_within_contract_same_defects_in_both_lengths(tmp_path):
    from ptd import dentro
    lib, base = str(tmp_path / "library"), str(tmp_path / "w")
    docs = plant.load_docs(DOCS)
    with contextlib.redirect_stdout(io.StringIO()):
        cli.main(["--library", lib, "--contracts", DOCS, "mock", "gaps"])
    library, _ = gaps.load_library(lib)
    ones = dentro.plant_within(DOCS, library, 7)
    assert ones, "algún contrato tiene que dar para plantar en su primera parte"
    for one in ones:
        full, short, long_ = docs[one["doc"]], one["recortado"], one["entero"]
        cut = one["info"]["cut"]
        assert long_ == short + full[cut:] and full[cut - 1] == "\n", "el entero es el recortado más el resto intacto"
        assert 0.30 * len(full) <= cut <= 0.55 * len(full)
        ke, kr = one["key"]["entero"], one["key"]["recortado"]
        strip = lambda rs: [{k: v for k, v in r.items() if k != "pos_frac"} for r in rs]
        assert strip(ke) == strip(kr), "la clave es la misma salvo la posición relativa"
        heads = plant.find_headings(full)
        for r in ke:
            assert long_[r["span"][0]:r["span"][1]] == (r["new"] if r["planted"] else r["orig"])
            assert r["span"][1] <= len(short)
            if r["family"] == "sub":
                assert r["anchor"][1] <= len(short), "el ancla también cae dentro del recorte"
            if r["kind"] == "xref_ghost":
                num = re.search(r"(\d+)\.(\d+)", r["new"])
                assert (int(num.group(1)), int(num.group(2))) not in heads, "el fantasma no existe en el contrato entero"
            if r["planted"] and r["family"] == "term":
                assert full.count(r["new"]) == 0, "el término alterado no aparece en el resto del contrato"
            if r["signature"]:
                assert normalize(long_).count(r["signature"]) == 1
    # el ciclo entero con revisiones simuladas: dos brazos, mismas variantes, informe emparejado
    with contextlib.redirect_stdout(io.StringIO()) as buf:
        cli.main(["--work", base, "--library", lib, "--contracts", DOCS, "dentro", "plant", "--seed", "7"])
        for arm in dentro.ARMS:
            cli.main(["--work", "%s-%s" % (base, arm), "mock", "reviews"])
        cli.main(["dentro", "report", "--long", base + "-entero", "--short", base + "-recortado"])
    text = buf.getvalue()
    assert "entero frente a recortado" in text and "| los tres |" in text and "Referencias que quedan colgando" in text
    ml = json.load(open(os.path.join(base + "-entero", "manifest.json")))
    ms = json.load(open(os.path.join(base + "-recortado", "manifest.json")))
    assert [v["id"] for v in ml["variants"]] == [v["id"] for v in ms["variants"]]
    assert all(a["chars"] > b["chars"] for a, b in zip(ml["variants"], ms["variants"]))
