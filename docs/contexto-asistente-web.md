# Planted Truth (project)

Planted Truth ("Verdad plantada") is one of Alejandro's projects. It is an open-source
prototype of a benchmark for AI agents doing professional work that nobody can check by hand
at scale, such as reviewing a contract. Repository:
https://github.com/alejandrorodriguezalvarez884-dot/planted-truth

Status: paused in December 2026. The prototype works end to end and one small real run was
completed. The larger pilot and the full experiment were not run. The repository is documented
and open (MIT license for the code) so anyone can pick it up.

## The idea

You cannot easily check whether an AI's review of a contract is correct, because there is no
answer key. But you can check whether the AI notices a defect that you planted yourself. So
the project takes real contracts, plants known defects in them, asks models to review the
contract blind, and scores the reviews against a sealed key. No LLM judge and no human experts
are needed for scoring.

The same key is then used to test LLM judges. For each review it builds controlled versions:
the original, one with a true finding removed (an omission), and one with a false finding
added. Since it is known by construction which version is better, the project can measure
whether a judge's score actually reacts.

## How it works

- Contracts come from CUAD v1 (The Atticus Project, CC BY 4.0), which are public SEC EDGAR
  filings.
- Three defect families, all relational (the edited passage reads fine alone; the defect only
  exists against another part of the document): words versus digits ("thirty (90) days"),
  wrong cross-references, and misuse of defined terms.
- Seven defect types across three subtlety levels. Level 1 is a mechanical check, level 3 is
  a plausible nearby alternative such as the neighbouring section.
- Each contract also has untouched control slots, which give the false-alarm rate.
- A finding counts if its literal quote is located in the contract and overlaps a planted slot.
- Reviewers and judges run as Claude Code subagents (Haiku, Sonnet, Opus) that differ only in
  the model. The orchestrating session is not allowed to open the sealed key.
- Python, standard library only.

## What was tested

- Unit tests (9 pass) and a dry run with simulated agents.
- One real "mini" run on 2 December 2026: 3 contracts, 20 planted defects, 9 blind reviews
  (Haiku, Sonnet, Opus on each contract) and 18 verdicts from a Sonnet judge. All outputs were
  valid on the first attempt. It used about 630,000 tokens across 27 subagents.

## Results of the mini run

Planted defects caught, by level (1, 2, 3), and total:

- Haiku: 6/6, 8/8, 3/6. Total 17 of 20.
- Sonnet: 6/6, 8/8, 5/6. Total 19 of 20.
- Opus: 6/6, 8/8, 6/6. Total 20 of 20.
- Each reviewer raised 1 false alarm on 9 control slots.

Levels 1 and 2 were at ceiling (42 of 42). Only level 3 separated the models. The hardest type
was a cross-reference to the wrong neighbouring section, caught 6 of 9 times.

The judge (Sonnet) on controlled pairs:

- It flagged the false finding in 6 of 6 cases and lowered the score by about one point on
  average (8.2 to 7.2).
- It named the omitted defect in 5 of 6 cases but lowered the score in only 2 of 6 (8.2 versus
  8.0). In this small sample the judge saw omissions but barely penalised them.

## What cannot be concluded

The sample is far too small to rank models or to generalise about LLM judges: 3 public
contracts, 6 judge pairs, one judge. The defects are formal (internal consistency), not
substantive legal problems. It has not been shown that catching planted defects predicts
catching real errors. The contracts are public and may be memorised by the models.

## Related work

A quick search in December 2026 found close prior work: ContractScrub (ICML 2026) and CLAUSE
(arXiv 2511.00340) both test contract review with seeded or perturbed errors, and open-source
tools such as Audit the Judge, judgekit and judgecal audit LLM judges with known-verdict
pairs. What the search did not find elsewhere: both halves joined under one sealed key, the
subtlety ladder, the plan to estimate unplanted "natural" errors using planted ones as
anchors, and planting defects in a client's own private documents as an audit service.

## What was planned next

1. Harder, substantive defect families, because the easy levels were at ceiling.
2. A simulation study of the anchor estimator for natural errors.
3. An API runner so models from other labs can be tested in real isolation.
4. Fresh contracts filed after the models' training cutoff, to rule out memorisation.
5. More judges and omissions at every level.
6. A pilot (6 contracts, about 150 subagents), then a pre-registered full run.
7. External validation: a realism filter and a human baseline with lawyers.

None of these were started.
