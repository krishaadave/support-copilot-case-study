# Limits: what is real in this repo, and what is not

This file exists so that nobody has to guess which parts of the case study are
evidence and which are method. The README makes the claims; this file says what
backs each one.

## What is real

These come from my own project records, and the README states them the same way:

- **600 support tickets queried in SQL.** The tickets belonged to the company and
  are not published.
- **18 support-agent interviews.** The notes are not published.
- **A 25-user pilot** inside one support team, over three months.
- **19 of 25 users still active at three months (76%).**
- **Median ticket handling time 30 minutes before the pilot, about 21 minutes during it.**
- **A 200-case evaluation set at 92% accuracy**, built with engineering and audited
  by the company's auditors, on their labelling and their scoring rule.

## What is not here, and cannot be

- **No customer data.** No ticket text, no order records, no customer names, no
  chat transcripts, no recordings.
- **No policy corpus.** The company's policy documents and the passages retrieved
  from them are not published.
- **No production code.** The pilot's retrieval stack, model provider, prompt text
  and infrastructure are the company's.
- **No case-level evaluation results.** My records hold the aggregate figure, not
  the per-case verdicts, so the 92% cannot be recomputed case by case here.
- **No pilot telemetry.** No per-ticket timings, no weekly activity series, no
  logs. The 30 minutes, the 21 minutes and the 76% are the numbers I recorded at
  the time, not a dataset in this repo.
- **No control group.** The handling-time comparison is before and during the
  pilot, not a randomised holdout.
- **The company is not named**, and neither are the support team, the helpdesk
  vendor or the model providers.
- **A way to check my own counts.** The 600 tickets and the 18 interviews are my
  records of what the work involved. Neither can be checked from this repository,
  and neither is a measurement anyone else can re-run.

## What the code in this repo is

`retrieval/reference_retriever.py` and `evaluation/harness.py` are a **reference
implementation, written for publication on 20 December 2026**. They implement the
method the case study describes: a ticket becomes a query, the query is scored
against a passage index, the top passages become a draft, every draft field is
marked grounded or needs review, and nothing is released without a person
deciding on each field.

The scoring design is the same one the public demo uses
([support-copilot-demo](https://github.com/krishaadave/support-copilot-demo)),
which is itself a reconstruction. It is **not** the production system, and it is
not a reconstruction of the company's code: it is a clean implementation of the
documented behaviour.

**Running this code does not reproduce 92%, 76%, or 30 minutes to 21 minutes.** It
has no pilot data and no case results to run against. What it does reproduce is
the mechanics, so a reader can see the logic and run it end to end on fictional
data.

## Numbers the code here cannot reproduce, and why

| Figure in the case study | Reproduced by this repo | Why not |
| --- | --- | --- |
| 92% on 200 cases | No | per-case verdicts are not in my records |
| 76% still active at three months | No | no pilot telemetry |
| 30 minutes to about 21 minutes, median | No | no ticket timestamps |
| 600 tickets, 18 interviews | No | the tickets and notes belong to the company |
| 200 cases in the evaluation set | The count only | the template has the fields for 200 rows; the cases are not here |
| 9 minutes, roughly 30% | Yes, as arithmetic | 9 / 30; it is a difference of two medians, not a computation over data |

## What is reconstructed, and labelled as reconstructed

- `docs/retrieval-and-prompting.md`: the documented method, reconstructed from
  the design work and from the demo. The production prompt text is not published.
- `evaluation/rubric.md`: the correctness rule and the judging arrangement,
  reconstructed from what the case study states. The company's own scoring sheet
  is not published, and the failure-category list is not in my records.
- `sql/schema.sql`: an **assumed** helpdesk schema. The pilot's real schema is
  the company's. The queries in `sql/ticket_triage.sql` are written against this
  assumption and are labelled that way.
- `evaluation/examples/fictional_cases.csv` and `retrieval/sample_corpus.json`:
  fictional, written to make the harness runnable. They are not drawn from the
  company and contain no real ticket, policy or customer.

## What a reader should not conclude

- That the copilot was better than a control. There was no control group in what
  I can show.
- That 92% predicts production accuracy. It is the company's audited measurement
  on a 200-case set built by the same team that built the retrieval.
- That the tool improved answer quality. The measured outcome was handling time
  and continued use; answer quality was gated by a human approval step, not
  measured by me.
- That the effect was caused by retrieval alone. A new tool in the hands of
  willing early users is part of the effect.
- That any of this generalises beyond one team, one policy set and three months.

## If you want to check the numbers yourself

You cannot, from this repo, and that is the honest answer. What you can check is
the method: run `python3 retrieval/reference_retriever.py --self-test`, then
`python3 evaluation/harness.py`, and read `evaluation/results_recorded.md` for the
one result my records do hold.
