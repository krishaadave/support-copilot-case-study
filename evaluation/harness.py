#!/usr/bin/env python3
"""
Evaluation harness for the support copilot's 200-case accuracy set.

STATUS: reconstructed for publication, 20 December 2026. This is the structure the
evaluation used, not the evaluation itself: the 200 cases, the verdicts and the
audit sheet are the company's and are not in this repo. Running this harness on the
fictional examples in evaluation/examples/ proves the harness works. It does not
reproduce the 92%, because there is nothing here to reproduce it from.

What a case is (see evaluation/rubric.md for the rule in words):
  case_id                a stable id, so a case can be argued about by name
  subject, body          the ticket, after redaction, exactly as the copilot sees it
  category               the queue's category, or blank
  expected_passage_ids   the passage id(s) an answer may legitimately cite,
                         separated by semicolons. More than one is allowed: two
                         passages can both settle the same question.
  expected_draft         "answer" or "refuse"
  expected_grounded_min  how many grounded fields a correct draft needs at least
  notes                  why the case exists, in one line

A case is scored correct when both halves hold:
  retrieval  the draft's grounded fields cite only expected passages, and every
             expected passage that must appear does appear in the top 3; or, for
             a refusal case, nothing was drafted.
  draft      the copilot answered when it should and refused when it should, and
             the grounded-field count meets the minimum.

Run it:
  python3 evaluation/harness.py                                  # fictional examples
  python3 evaluation/harness.py --cases evaluation/cases_template.csv
  python3 evaluation/harness.py --cases my_cases.csv --out /tmp/results.csv
"""
import argparse
import csv
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(ROOT, "retrieval"))

import reference_retriever as rr  # noqa: E402

DEFAULT_CASES = os.path.join(HERE, "examples", "fictional_cases.csv")
REQUIRED_COLUMNS = ["case_id", "subject", "body", "category", "expected_passage_ids",
                    "expected_draft", "expected_grounded_min", "notes"]


def load_cases(path):
    with open(path, newline="", encoding="utf-8") as fh:
        rows = list(csv.DictReader(fh))
    if rows:
        missing = [c for c in REQUIRED_COLUMNS if c not in rows[0]]
        if missing:
            raise SystemExit("cases file is missing columns: " + ", ".join(missing))
    return rows


def score_case(row, retriever):
    expected_ids = [p.strip() for p in (row.get("expected_passage_ids") or "").split(";") if p.strip()]
    want = (row.get("expected_draft") or "").strip().lower()
    try:
        min_grounded = int(row.get("expected_grounded_min") or 0)
    except ValueError:
        min_grounded = 0

    ticket = {"subject": row.get("subject", ""), "body": row.get("body", ""),
              "category": row.get("category", "")}
    query = rr.build_query(ticket)
    if "text" not in query:
        raise SystemExit("build_query() did not return a text field: the harness and the "
                         "retriever have drifted apart, and this run would be meaningless")
    retrieval = retriever.retrieve(query)
    fields = rr.draft(query["text"], retrieval)

    retrieved = [r["doc"]["id"] for r in retrieval["all"]]
    grounded = [f for f in fields if f["status"] == "grounded"]

    if want == "refuse":
        answered = bool(fields)
        # A refusal only counts if a gate produced it. An empty draft from a crash or a
        # silent failure is not a refusal, and scoring it as one would flatter the system.
        gate_refused = retrieval["reason"] in ("too-short", "uncovered", "no-score")
        retrieval_ok = (not answered) and gate_refused
        draft_ok = (not answered) and gate_refused
    else:
        answered = bool(fields)
        # Citations are written "passage_id / section", so the id is the first token.
        cites_ok = all((f["citation"] or "").split(" / ")[0] in expected_ids for f in grounded) if grounded else False
        hit_ok = any(i in retrieved for i in expected_ids)
        # The retrieval half asks only whether the right passage was found and cited;
        # the grounded-count minimum is a draft-level condition, checked in draft_ok.
        retrieval_ok = hit_ok and cites_ok
        draft_ok = answered and len(grounded) >= min_grounded and cites_ok

    return {
        "case_id": row.get("case_id", ""),
        "expected_draft": want,
        "answered": answered,
        "reason": retrieval["reason"],
        "confidence": retrieval["confidence"],
        "retrieved": ";".join(retrieved),
        "grounded": len(grounded),
        "retrieval_ok": retrieval_ok,
        "draft_ok": draft_ok,
        "correct": retrieval_ok and draft_ok,
    }


def main(argv=None):
    ap = argparse.ArgumentParser(description="Score a case set against the reference retriever.")
    ap.add_argument("--cases", default=DEFAULT_CASES, help="cases CSV")
    ap.add_argument("--corpus", default=rr.DEFAULT_CORPUS, help="passage corpus JSON")
    ap.add_argument("--out", help="write per-case results to this CSV path")
    args = ap.parse_args(argv)

    rows = load_cases(args.cases)
    if not rows:
        print("0 cases in %s. Nothing to score. Fill the template and run again." % args.cases)
        return 0

    retriever = rr.Retriever(rr.load_corpus(args.corpus))
    results = [score_case(r, retriever) for r in rows]

    correct = sum(1 for r in results if r["correct"])
    answer_cases = [r for r in results if r["expected_draft"] == "answer"]
    refuse_cases = [r for r in results if r["expected_draft"] == "refuse"]
    # Each count is taken inside its own group, so neither can be inflated by the other.
    answered = sum(1 for r in answer_cases if r["answered"])
    refused = sum(1 for r in refuse_cases if not r["answered"])

    print("cases scored      %d" % len(results))
    print("correct           %d  (%.1f%%)" % (correct, 100.0 * correct / len(results)))
    print("answered          %d of %d answer cases" % (answered, len(answer_cases)))
    print("refused           %d of %d refuse cases" % (refused, len(refuse_cases)))
    print()
    print("%-8s %-7s %-9s %-8s %-6s %s" % ("case", "correct", "decision", "conf", "ground", "retrieved"))
    for r in results:
        print("%-8s %-7s %-9s %-8s %-6d %s" % (
            r["case_id"], "yes" if r["correct"] else "NO", r["reason"], r["confidence"],
            r["grounded"], r["retrieved"] or "-"))

    if args.out:
        with open(args.out, "w", newline="", encoding="utf-8") as fh:
            w = csv.DictWriter(fh, fieldnames=list(results[0].keys()))
            w.writeheader()
            w.writerows(results)
        print("\nper-case results written to %s" % args.out)

    print("\nThis is a check of the harness, not of the pilot: the 200 real cases and their"
          "\nverdicts are the company's and are not in this repo. See evaluation/results_recorded.md.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
