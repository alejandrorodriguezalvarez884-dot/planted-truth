# Planted Truth

**You cannot check the answer, but you can control the question.**

Planted Truth is a prototype for evaluating AI agents on professional work that nobody can
verify by hand at scale, without trusting another LLM to do the grading. It plants known
defects in real contracts, asks models to review them blind, and scores the reviews against a
sealed key. The same key is then used to test the graders themselves.

> **Status: paused (December 2026).** The prototype works end to end and one small run with
> real models was completed. The pilot and the full experiment were not run. The repository is
> left documented and open for anyone who wants to pick it up or reuse parts of it.

## The problem

When an AI agent reviews a contract, audits a report or checks a filing, there is no answer
key. Two ways of grading that work are common, and both fall short:

- **Human experts** are slow and expensive, and they disagree with each other.
- **An LLM judge** is cheap and fast, but its score is only as good as what the judge itself
  notices. If the judge misses the same things the reviewer missed, the score looks fine and
  nobody finds out.

So the question behind this project is not only "how good is the reviewer?" but "does the
grade react to what matters?"

## The idea

You cannot tell whether a review of a contract is correct. You can tell whether the reviewer
saw a defect that you put there yourself.

That shifts the control from the response to the stimulus. The truth is not discovered by a
grader after the fact; it is manufactured before the test. Analytical chemistry does the same
when it adds a known amount of a substance to a sample to see how much the method recovers,
and software inspection has long seeded bugs to estimate how many real ones remain.

## Principles

**Truth by construction.** Every scored item is a defect the harness planted, so scoring is a
lookup, not a judgment. No model and no person decides whether a finding was right.

**Defects that leave no local trace.** All planted defects are relational: the edited passage
reads perfectly well by itself, and the defect exists only against another part of the
document. "Thirty (90) days" is wrong only because words and digits disagree; "Section 5.6"
is wrong only because the matter is dealt with in 3.2. A reviewer has to read the document,
not spot an odd sentence.

**Measure caution, not only detection.** Each contract keeps control slots that are never
edited. The same matching rule applied to them gives a false-alarm rate, so a reviewer that
flags everything is not rewarded. Results are reported with d′ from signal detection theory,
which separates how well a reviewer discriminates from how trigger-happy it is.

**Difficulty is a dial.** Defects come in three levels of subtlety, from a mechanical check
(a section that does not exist) to a plausible neighbour (the section next door). The ordering
is a hypothesis. If the data orders the levels differently, the data wins and gets published
that way.

**Grade the grader with the same key.** From each scored review the harness builds versions
whose relative quality is known by construction: the original, one with a true finding removed
and one with a false finding added. A judge scores each version separately and blind. If the
judge's score does not move, the judge is not seeing it.

**The orchestrator is blind too.** The answer key is sealed, and the agent that runs the
experiment is itself a model under evaluation, so it is not allowed to open it. A run in which
the orchestrator saw the key is contaminated and has to be repeated.

**Decide in advance what would change your mind.** The protocol fixes hypotheses, thresholds
and stopping rules before the full run, including the result that would refute the main
thesis.

## What gets planted

| Family | Example | Levels |
|---|---|---|
| Words versus digits | "thirty (30) days" becomes "thirty (90) days" | far value (1), near value (2) |
| Cross-reference | "Section 4.4" becomes "Section 27.4" | nonexistent (1), another article (2), neighbouring section (3) |
| Defined term | "Confidential Information" becomes "Proprietary Information" | undefined party (2), undefined variant (3) |

## What one small run showed

A single `mini` run on 2 December 2026: 3 contracts, 20 planted defects, 9 blind reviews and
18 verdicts from one judge. Full report (in Spanish):
[`results/20261202-1412-mini.md`](results/20261202-1412-mini.md).

| Reviewer | Level 1 | Level 2 | Level 3 | Total | False alarms |
|---|---|---|---|---|---|
| Claude Haiku | 6/6 | 8/8 | 3/6 | 17/20 | 1/9 |
| Claude Sonnet | 6/6 | 8/8 | 5/6 | 19/20 | 1/9 |
| Claude Opus | 6/6 | 8/8 | 6/6 | 20/20 | 1/9 |

- Levels 1 and 2 were at ceiling. Only level 3 separated the models.
- The judge (Sonnet) flagged the false finding in 6 of 6 pairs and took about a point off.
- The judge named the omitted defect in 5 of 6 pairs, but lowered the score in only 2. In this
  sample it saw omissions and barely charged for them.

This is a check that the pipeline works, not a result. Three public contracts, six judge pairs
and one judge cannot rank models or support a general claim about LLM judges.

## What this does not claim

- **That catching planted defects means reviewing well.** The defects here are formal
  (internal consistency). Substantive ones, such as a clause that contradicts another, were
  planned and not built. Nothing here shows that performance on planted defects predicts
  performance on real errors.
- **That the contracts are unseen.** They are public SEC filings and may be memorised. The
  full experiment was meant to use contracts filed after the models' training cutoff.
- **That the reviewers were isolated.** Subagents are kept blind by instructions and a sealed
  file, not by a sandbox. The full experiment was meant to call models through an API.
- **That the defect library is secret.** The protocol planned to keep it private so models
  could not train on it. Publishing this repository gives that up; a serious rerun should use
  new families and seeds.

## Related work

Neither half of the idea is new. A quick search in December 2026 found
[ContractScrub](https://icml.cc/virtual/2026/80622) and
[CLAUSE](https://arxiv.org/abs/2511.00340) for contract review with seeded or perturbed
errors, and open-source judge auditors such as
[Audit the Judge](https://oecd.ai/en/catalogue/tools/1norqaqaudit-the-judge) that test LLM
judges with pairs of known verdict. What that search did not turn up elsewhere is the
combination: one sealed key that scores reviewers and also builds the judge's test, a
subtlety ladder, and the plan to estimate unplanted errors by using the planted ones as
anchors. See [`docs/ESTADO.md`](docs/ESTADO.md) for the details and the caveats of that
search.

## Running it

Python 3.9 or later, standard library only. Nothing to install.

```
python3 -m ptd demo        # full run with simulated agents, in seconds
python3 -m pytest -q
```

A run with real models is orchestrated from Claude Code, which launches the reviewers and
judges as subagents. Open a session on this repository and ask it to "run the mini pilot
following CLAUDE.md". The `mini` size uses about 27 subagents and roughly 630,000 tokens.

## Documentation

The working documents are in Spanish.

- [`docs/ESTADO.md`](docs/ESTADO.md): project status, tests run, results, related work and
  what to do next.
- [`docs/PROTOCOLO.md`](docs/PROTOCOLO.md): hypotheses, design and criteria fixed in advance.
- [`docs/SIGUIENTE.md`](docs/SIGUIENTE.md): the remaining work, item by item.
- [`CLAUDE.md`](CLAUDE.md): rules for running an experiment from Claude Code.
- [`docs/contexto-asistente-web.md`](docs/contexto-asistente-web.md): a short summary of the
  project in English.

## License and data

The code is released under the MIT license; see [`LICENSE`](LICENSE).

The contracts in `data/contracts/` are not covered by it. They come from CUAD v1 (The Atticus
Project) under CC BY 4.0; see [`data/ATTRIBUTION.md`](data/ATTRIBUTION.md). The variants with
planted defects that this repository generates are derivative works made to evaluate models.
They are not authentic versions of those contracts and must not circulate as such.
