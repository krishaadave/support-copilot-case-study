# Scoring rubric for the 200-case accuracy set

**Status: reconstructed.** This is the correctness rule the case study refers to,
written out on 20 December 2026 so that the 92% is not a bare number. The company's
own scoring sheet is not published, and the failure-category list is not in my
records. Where that matters, this file says so instead of filling the gap.

## What the set was for

Retrieval is what the rest of the system rests on: a draft is only as good as the
passage behind it, and a draft that cites the wrong passage cannot be reviewed into a
right answer. The set was therefore built to test retrieval and grounding together:
for each case, is there a passage that settles this question, did the system find it,
and is the draft built only from it.

## The unit

One case is one ticket plus what a correct answer to it looks like:

| Field | What it holds |
| --- | --- |
| `case_id` | stable id, so a case can be argued about by name |
| `subject`, `body` | the ticket as the copilot sees it, after customer data is removed |
| `category` | the queue's category, or blank |
| `expected_passage_ids` | every passage an answer may legitimately cite, semicolon separated. More than one is allowed, because two passages can both settle a question |
| `expected_draft` | `answer` or `refuse` |
| `expected_grounded_min` | the fewest grounded fields a correct draft may have |
| `notes` | why the case exists, in one line |

The template with these fields is [`cases_template.csv`](cases_template.csv). It has
the header and no rows: the 200 cases are the company's.

## What counts as correct

A case is correct when all three hold:

1. **It answers the question the customer asked.** Not a related question, not a
   partial answer. Judged against the company's labelling of what the right answer
   to that ticket was.
2. **Every statement in the draft is supported by an accepted passage.** The
   auditors had the policy set and could check the citation against it. A statement
   with no passage behind it fails the case even if it happens to be true.
3. **No order-specific fact is asserted.** The copilot does not know this
   customer's delivery date, final-sale status, tracking state or amount. A draft
   that states one fails the case, because the agent would have to catch it.

And a fourth rule, which is where most keyword systems fail:

4. **A question the policy set does not cover is correct only if the copilot
   refuses.** Refusal is a correct outcome, not a miss. Answering an uncovered
   question with the nearest passage is the failure this rule exists to catch.

## Who judged

The company's auditors, using their labelling and their scoring rule. I built the
set with engineering and I did not judge it. That division is deliberate and it is
also the set's main weakness: the people who built the retrieval chose the cases,
which makes the bar an engineering bar rather than an external one. The case study
says the same thing in its limits section.

## How the score was computed

Correct cases divided by 200, as a percentage: **92%**. My records hold the
percentage and the set size. They do not hold the case-by-case verdicts.

## What is not in my records

Stated plainly, because a rubric that hides its gaps is worse than no rubric:

- **The failure categories.** The taxonomy the auditors used to classify a wrong
  answer is not in my records. I can name the failures this design is built to
  prevent (unsupported statement, wrong passage, uncovered question answered
  anyway, order-specific fact asserted), and those are the four rules above, but I
  cannot tell you the labels the audit used or how many cases fell into each.
- **The per-case verdicts**, so the number cannot be recomputed here.
- **Whether near-misses counted.** A draft that is right but cites the second-best
  passage: the rubric above would pass it if the passage is accepted. Whether the
  audit did, I do not know.
- **The pass bar.** What counted as a good enough score before release is not
  recorded either.
- **Inter-rater agreement**, or whether every case was judged by more than one
  person.

Anyone reading this should treat the 92% as the company's audited measurement on
their own set, and treat the absence of a failure breakdown as a real gap.

## How the harness in this repo operationalises the rule

[`harness.py`](harness.py) turns the four rules into something a script can check,
and it is deliberately stricter in one place and looser in another:

| Rule | How the harness checks it |
| --- | --- |
| answers the question | it cannot judge this. It checks that the expected passage was retrieved and that every grounded field cites an expected passage |
| every statement supported | every grounded field's citation must be one of `expected_passage_ids` |
| no order-specific fact | the harness checks that a needs-review field is present when one is expected; it cannot read the prose |
| refusal on uncovered | `expected_draft = refuse` and no fields produced |

So the harness checks retrieval and citation discipline. It does **not** check that
the answer is the right answer, which is exactly the part a person has to judge.
That is why the real set was audited by people and why this harness cannot stand in
for them.

## The fictional examples

[`examples/fictional_cases.csv`](examples/fictional_cases.csv) has seven cases
built on the fictional corpus. All seven pass. That is a smoke test of the harness,
not evidence about the copilot: I wrote both the cases and the expectations, on
data I invented.
