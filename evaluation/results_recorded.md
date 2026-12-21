# The recorded result, and only the recorded result

## What my records hold

- **200 cases** in the evaluation set, built with engineering.
- **92% accuracy**, audited by the company's auditors, using their labelling and
  their scoring rule.
- The set tested retrieval and grounding together: the right passage found, and the
  draft built only from it.

## What that is as a count

92% of 200 is **184 cases**. That is arithmetic on the recorded percentage, not a
recorded case count: my records hold the percentage and the set size, and I have
written the count here as arithmetic so nobody mistakes it for a stored figure.

## What is not recorded

- The per-case verdicts, so nothing here can be recomputed case by case.
- The failure breakdown: which cases failed, and under what category.
- The set's composition: how many cases per policy area, how many refusal cases,
  how the cases were sampled from real tickets.
- The pass bar, and who signed off the audit.
- Any second reader or inter-rater agreement.

## What this means for the number

The 92% is a real measurement, taken by people who could check every answer against
the policy set, on a set built by the team that built the retrieval. It is the
strongest number in the case study and it is still an internal number: it is not a
benchmark, it is not from production traffic, and it is not reproducible from
anything in this repository.

The case study says this in its own words. This file exists so the claim and its
limits are in the same place.

## What can be reproduced here

The method, not the result:

```bash
python3 retrieval/reference_retriever.py --self-test      # 14 checks of the mechanics
python3 evaluation/harness.py                             # 7 fictional cases through the harness
```

Both run on the fictional corpus. Neither touches the pilot's numbers, because the
pilot's numbers are not here.
