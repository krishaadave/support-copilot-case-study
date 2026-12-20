#!/usr/bin/env python3
"""
Reference implementation of the support copilot's retrieval, drafting and release gate.

STATUS: reconstructed for publication, 20 December 2026. This is a clean Python
implementation of the method described in docs/retrieval-and-prompting.md. It is
not the production system: the pilot's retrieval stack, model and prompt text are
the company's and are not published. It runs on the fictional corpus in this
folder, which is reused from the public demo.

What it does, in order:
  1. takes a ticket (subject, body, category) and redacts customer data from it;
  2. turns what is left into a query (terms plus structured filters);
  3. scores the corpus passages against those terms (weighted term counts, IDF);
  4. refuses to draft when the corpus does not cover the question;
  5. drafts field by field, each field marked grounded or needs review, with a
     citation for the grounded ones;
  6. holds the draft behind a per-field release gate.

Standard library only. Python 3.8 or newer.

Run it:
  python3 retrieval/reference_retriever.py --self-test
  python3 retrieval/reference_retriever.py --ticket "My order arrived damaged, what can I do?"
  python3 retrieval/reference_retriever.py --ticket-file /tmp/ticket.json --json
"""
import argparse
import json
import math
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
DEFAULT_CORPUS = os.path.join(HERE, "sample_corpus.json")

# Gates and scoring constants. These are the demo's own settings, kept unchanged
# so the behaviour described in the docs is the behaviour you get here.
TOP_K = 3
MIN_SCORE = 2.0
STRONG_SCORE = 4.0
MIN_TERMS = 2
MIN_COVERAGE = 0.5
MAX_COUNT = 4
WEIGHTS = {"title": 3, "section": 2, "tag": 2, "text": 1}

STOPWORDS = set("""
a an the is are was were be been being am do does did doing have has had having
i me my we our you your he she it its they them their this that these those
for of to in on at by with from as and or but if then than so such what when where
which who whom how why can could should would will shall may might must not no yes
about into over under after before during between out up down off again more most
some any all each other own same too very just also there here get got want need
please help tell say said ask let make made take give
hasn haven isn aren wasn weren doesn didn don won wouldn couldn shouldn
""".split())

# The queue's category is a weak signal: it adds terms, it does not filter.
CATEGORY_TERMS = {
    "returns": ["return", "refund", "eligibility"],
    "refunds": ["refund", "card", "payment"],
    "shipping": ["delivery", "dispatch", "tracking"],
    "damage": ["damaged", "faulty", "photos"],
    "warranty": ["warranty", "defect", "repair"],
    "payments": ["payment", "card", "hold"],
    "account": ["account", "data", "deletion"],
    "cancellation": ["cancel", "dispatch", "change"],
}

ORDER_RE = re.compile(r"\b(?:order|invoice|reference|ref|ticket)[\s#:.-]*([a-z]{0,4}-?\d{3,})\b", re.I)
EMAIL_RE = re.compile(r"[\w.+-]+@[\w-]+\.[\w.-]+")
PHONE_RE = re.compile(r"\+?\d[\d\s().-]{7,}\d")
LONGNUM_RE = re.compile(r"\b\d{9,}\b")


def stem(t):
    """Crude suffix stripping so that damaged / damage / damages land on one term.

    Deliberately not a real stemmer: it is the demo's rule, and it is applied in
    the same order here so both implementations rank the same way.
    """
    if len(t) > 4 and t.endswith("ies"):
        t = t[:-3] + "y"
    if len(t) > 4 and t.endswith("ing"):
        t = t[:-3]
    elif len(t) > 4 and t.endswith("ed"):
        t = t[:-2]
    elif len(t) > 4 and t.endswith("es"):
        t = t[:-2]
    elif len(t) > 4 and t.endswith("s") and not t.endswith("ss"):
        t = t[:-1]
    if len(t) > 4 and len(t) >= 2 and t[-1] == t[-2] and t[-1] in "bdfglmnprt":
        t = t[:-1]
    if len(t) > 4 and t.endswith("y"):
        t = t[:-1]
    if len(t) > 4 and t.endswith("e"):
        t = t[:-1]
    return t


def tokenize(text):
    raw = re.findall(r"[a-z0-9]+", str(text or "").lower())
    return [stem(t) for t in raw if len(t) > 2 and t not in STOPWORDS]


def sentences(text):
    return [s.strip() for s in re.split(r"(?<=[.!?])\s+", str(text)) if s.strip()]


def redact(text):
    """Remove customer data before anything reaches an index or a model.

    Returns (clean_text, kinds_removed). The kinds are what the caller logs; the
    values themselves are never kept.
    """
    kinds = []

    def swap(pattern, label):
        nonlocal text
        found = pattern.findall(text)
        if found:
            kinds.append(label)
            text = pattern.sub("[" + label + "]", text)

    swap(ORDER_RE, "order")
    swap(EMAIL_RE, "email")
    swap(PHONE_RE, "phone")
    swap(LONGNUM_RE, "long-number")
    return text, kinds


def build_query(ticket):
    """Turn a ticket into a query. See docs/retrieval-and-prompting.md, stage 2."""
    subject = ticket.get("subject", "")
    body = ticket.get("body", "")
    category = (ticket.get("category") or "").strip().lower()

    clean_subject, kinds_a = redact(subject)
    clean_body, kinds_b = redact(body)
    clean = (clean_subject + " " + clean_body).strip()
    clean = re.sub(r"\s+", " ", clean)

    # The placeholders are for display. If they were tokenised they would become query
    # terms ("order", "email", "phone"), which is exactly the noise redaction removed.
    term_text = re.sub(r"\[[a-z-]+\]", " ", clean)
    customer_terms = []
    for t in tokenize(term_text):
        if t not in customer_terms:
            customer_terms.append(t)
    terms = list(customer_terms)
    for t in tokenize(" ".join(CATEGORY_TERMS.get(category, []))):
        if t not in terms:
            terms.append(t)

    filters = {k: ticket[k] for k in ("product_line", "region", "customer_type") if ticket.get(k)}
    return {
        "text": clean,
        "terms": terms,
        "customer_terms": customer_terms,
        "category": category or None,
        "filters": filters,
        "redacted": sorted(set(kinds_a + kinds_b)),
    }


class Retriever:
    def __init__(self, passages):
        self.passages = passages
        self.index = []
        self.df = {}
        for p in passages:
            counts = {}
            self._add(counts, p.get("title", ""), WEIGHTS["title"])
            self._add(counts, p.get("section", ""), WEIGHTS["section"])
            for tag in p.get("tags", []):
                self._add(counts, tag, WEIGHTS["tag"])
            self._add(counts, p.get("text", ""), WEIGHTS["text"])
            self.index.append({"doc": p, "counts": counts})
        for entry in self.index:
            for term in entry["counts"]:
                self.df[term] = self.df.get(term, 0) + 1

    @staticmethod
    def _add(counts, text, weight):
        for t in tokenize(text):
            counts[t] = counts.get(t, 0) + weight

    def idf(self, term):
        df = self.df.get(term, 0)
        if not df:
            return 0.0
        return math.log(1 + len(self.passages) / df)

    def retrieve(self, query):
        terms = query["terms"]
        # Enough-words and coverage are judged on what the customer said, not on the
        # category terms the queue added: otherwise a one-word ticket in a tagged
        # category would pass the gate on the category's own words.
        customer_terms = query.get("customer_terms", terms)
        known = [t for t in terms if t in self.df]
        coverage = (len(known) / len(customer_terms)) if customer_terms else 0.0

        results = []
        for entry in self.index:
            doc = entry["doc"]
            skip = False
            for key, value in query["filters"].items():
                if doc.get(key) not in (None, value):
                    skip = True
                    break
            if skip:
                continue
            score = 0.0
            matched = []
            for t in terms:
                c = entry["counts"].get(t, 0)
                if c:
                    score += self.idf(t) * min(c, MAX_COUNT)
                    matched.append(t)
            if score > 0:
                results.append({"doc": doc, "score": round(score, 2), "matched": matched})
        results.sort(key=lambda r: (-r["score"], r["doc"]["id"]))

        top = results[:TOP_K]
        enough_words = len(customer_terms) >= MIN_TERMS
        covered = enough_words and coverage >= MIN_COVERAGE and bool(known)
        usable = [r for r in top if r["score"] >= MIN_SCORE] if covered else []

        if not enough_words:
            reason = "too-short"
        elif not covered:
            reason = "uncovered"
        elif not usable:
            reason = "no-score"
        else:
            reason = "ok"

        if not covered:
            confidence = "none"
        elif top and top[0]["score"] >= STRONG_SCORE and len(top[0]["matched"]) >= 2:
            confidence = "strong"
        else:
            confidence = "partial" if usable else "none"

        return {
            "terms": terms,
            "customer_terms": customer_terms,
            "known": known,
            "coverage": round(coverage, 3),
            "reason": reason,
            "covered": covered,
            "confidence": confidence,
            "all": top,
            "usable": usable,
        }


NEEDS_REVIEW_RULES = [
    (r"damag|broken|faulty|crack", "Order specifics: the order number, the delivery date and the damage photos for this customer. The corpus sets the rule, the order record holds the facts."),
    (r"refund|money|card|upi|charged|charge", "Order specifics: which items are being returned, the delivery date that starts the return window, and the amount due back on this order."),
    (r"return|send back|exchange", "Order specifics: the delivery date that starts the return window, and whether any item in this order is final sale or opened personal care."),
    (r"account|delete|data|privacy", "Account specifics: which account is asking, and whether the identity check has been completed."),
    (r"address|cancel|change my order|edit my order", "Order specifics: whether this order has already been dispatched, and the address on file."),
    (r"\b(late|missing|lost|arrive|arrival|track|tracking|deliver|delivery)\b", "Order specifics: the order number, dispatch date and current tracking status for this customer."),
    (r"warrant|defect|repair", "Order specifics: the order number used as proof of purchase, and the date the item was bought."),
    (r"\b(pay|payment|cash|method|hold)\b", "Order specifics: the payment method used on this order, and the amount held or charged."),
]


def needs_review_text(question):
    q = (question or "").lower()
    for pattern, text in NEEDS_REVIEW_RULES:
        if re.search(pattern, q):
            return text
    return "Customer specifics: the account and order data this question depends on. The corpus cannot supply it."


def draft(question, retrieval):
    """Assemble the draft field by field. Empty list means the copilot refused."""
    fields = []
    if not retrieval["usable"]:
        return fields
    source = retrieval["usable"][0]["doc"]

    scored = []
    for s in sentences(source.get("text", "")):
        terms = tokenize(s)
        score = sum(1 for t in retrieval["terms"] if t in terms)
        scored.append({"text": s, "score": score})
    picked = [s for s in scored if s["score"] > 0][:2]
    if not picked:
        first = sentences(source.get("text", ""))
        picked = [{"text": first[0], "score": 0}] if first else []

    for s in picked:
        grounded = s["score"] > 0
        fields.append({
            "text": s["text"],
            "status": "grounded" if grounded else "needs-review",
            "citation": (source["id"] + " / " + source.get("section", "")) if grounded else None,
            "note": ("Quoted from the policy corpus. The reviewer can still edit it, which drops the grounding."
                     if grounded else
                     "The passage matched the question but no single sentence covers it, so a person has to confirm the wording."),
        })

    fields.append({
        "text": needs_review_text(question),
        "status": "needs-review",
        "citation": None,
        "note": "Not answerable from the policy corpus. A support agent has to check the order or account record before this can be released.",
    })
    return fields


def release_gate(fields, decisions):
    """Every field needs a decision. Escalation blocks the release.

    decisions maps field index to "accept", "edit" or "escalate".
    """
    blocking = []
    for i, field in enumerate(fields):
        if isinstance(decisions, dict):
            d = decisions.get(i, decisions.get(str(i)))
        else:
            d = None
        if d is None and isinstance(decisions, list) and i < len(decisions):
            d = decisions[i]
        if d not in ("accept", "edit", "escalate"):
            blocking.append({"field": i, "reason": "undecided"})
        elif d == "escalate":
            blocking.append({"field": i, "reason": "escalated"})
    return {"allowed": not blocking, "blocking": blocking}


def load_corpus(path):
    with open(path, encoding="utf-8") as fh:
        data = json.load(fh)
    passages = data["passages"] if isinstance(data, dict) else data
    for p in passages:
        missing = [k for k in ("id", "section", "text") if not p.get(k)]
        if missing:
            raise SystemExit("corpus passage is missing %s: %r" % (", ".join(missing), p.get("id")))
    return passages


def analyse(ticket, corpus_path=DEFAULT_CORPUS):
    query = build_query(ticket)
    retriever = Retriever(load_corpus(corpus_path))
    retrieval = retriever.retrieve(query)
    fields = draft(query["text"], retrieval)
    return {"query": query, "retrieval": retrieval, "fields": fields}


def self_test():
    failures = []
    checks = [0]

    def check(name, condition, detail=""):
        checks[0] += 1
        if not condition:
            failures.append(f"{name}: {detail}")

    # 1. A covered question retrieves the right passage and drafts grounded fields.
    out = analyse({"subject": "My order arrived damaged, what can I do?", "body": "", "category": "damage"})
    ids = [r["doc"]["id"] for r in out["retrieval"]["usable"]]
    check("damage question retrieves damage-01", "damage-01" in ids, f"got {ids}")
    check("damage question drafts fields", len(out["fields"]) >= 2, f"got {len(out['fields'])}")
    check("first field is grounded with a citation",
          out["fields"][0]["status"] == "grounded" and (out["fields"][0]["citation"] or "").startswith("damage-01"),
          str(out["fields"][0]))
    check("one field is always needs review",
          any(f["status"] == "needs-review" for f in out["fields"]), str(out["fields"]))

    # 2. A question the corpus does not cover is refused, not answered.
    out = analyse({"subject": "Do you price match a competitor's sale?", "body": "", "category": ""})
    check("uncovered question is refused", out["retrieval"]["reason"] == "uncovered", out["retrieval"]["reason"])
    check("uncovered question drafts nothing", out["fields"] == [], str(out["fields"]))

    # 3. A one-word question is refused as too short.
    out = analyse({"subject": "refund", "body": "", "category": ""})
    check("one-word question is too short", out["retrieval"]["reason"] == "too-short", out["retrieval"]["reason"])

    # 4. Customer data never reaches the query.
    q = build_query({"subject": "Where is my refund? Order 5541209",
                     "body": "Email me at priya.sharma@example.com or call +91 98765 43210",
                     "category": "refunds"})
    check("order number redacted", "[order]" in q["text"], q["text"])
    check("email redacted", "[email]" in q["text"], q["text"])
    check("phone redacted", "[phone]" in q["text"], q["text"])
    check("no original digits left", "5541209" not in q["text"] and "98765" not in q["text"], q["text"])

    # 5. The release gate blocks until every field is decided, and on any escalation.
    fields = [{"status": "grounded"}, {"status": "needs-review"}]
    check("undecided field blocks release", release_gate(fields, {0: "accept"})["allowed"] is False)
    check("escalation blocks release", release_gate(fields, {0: "accept", 1: "escalate"})["allowed"] is False)
    check("all decided releases", release_gate(fields, {0: "accept", 1: "edit"})["allowed"] is True)

    if failures:
        print("SELF-TEST FAILED")
        for f in failures:
            print("  -", f)
        return 1
    print("SELF-TEST PASSED: %d checks, 0 failures" % checks[0])
    return 0


def main(argv=None):
    ap = argparse.ArgumentParser(description="Reference retriever for the support copilot case study.")
    ap.add_argument("--corpus", default=DEFAULT_CORPUS, help="passage corpus JSON")
    ap.add_argument("--ticket", help="ticket text, treated as the subject")
    ap.add_argument("--ticket-file", help="JSON file with subject, body and category")
    ap.add_argument("--category", default="", help="the queue's category, used as a weak signal")
    ap.add_argument("--json", action="store_true", help="print the whole result as JSON")
    ap.add_argument("--self-test", action="store_true", help="run the built-in checks and exit")
    args = ap.parse_args(argv)

    if args.self_test:
        return self_test()

    if args.ticket_file:
        with open(args.ticket_file, encoding="utf-8") as fh:
            ticket = json.load(fh)
        if not isinstance(ticket, dict):
            raise SystemExit("ticket file must be a JSON object with subject, body and category")
    elif args.ticket:
        ticket = {"subject": args.ticket, "body": "", "category": args.category}
    else:
        ap.error("give --ticket, --ticket-file or --self-test")

    out = analyse(ticket, args.corpus)

    if args.json:
        print(json.dumps(out, indent=2, ensure_ascii=False))
        return 0

    r = out["retrieval"]
    print("QUERY:", out["query"]["text"])
    print("TERMS:", ", ".join(r["terms"]) or "(none)")
    print("COVERAGE: %d of %d content words appear in the corpus" % (len(r["known"]), len(r["terms"])))
    print("DECISION:", r["reason"], "| confidence:", r["confidence"])
    print()
    if not r["all"]:
        print("No passage scored. Nothing is drafted.")
        return 0
    for hit in r["all"]:
        flag = "" if hit["score"] >= MIN_SCORE else "  (below threshold)"
        print("  %-14s %-38s score %.2f%s" % (hit["doc"]["id"], hit["doc"].get("section", ""), hit["score"], flag))
        print("      matched: %s" % (", ".join(hit["matched"]) or "none"))
    print()
    if not out["fields"]:
        print("REFUSED: no draft. %s" % {
            "too-short": "the question has fewer than two content words.",
            "uncovered": "less than half of its content words appear anywhere in the corpus.",
            "no-score": "no passage scored above the match threshold.",
        }.get(r["reason"], ""))
        return 0
    print("DRAFT")
    for i, f in enumerate(out["fields"], 1):
        print("  Field %d  [%s]%s" % (i, f["status"], ("  " + f["citation"]) if f["citation"] else ""))
        print("    %s" % f["text"])
        print("    note: %s" % f["note"])

    # The gate, exercised on the command line rather than only in the self-test: with no
    # decisions given, nothing is releasable, which is the point of the gate.
    gate = release_gate(out["fields"], {})
    print()
    print("RELEASE: %s" % ("allowed" if gate["allowed"] else "blocked"))
    if not gate["allowed"]:
        print("  %d of %d field(s) undecided. A release needs accept, edit or escalate on"
              % (len(gate["blocking"]), len(out["fields"])))
        print("  every field; see release_gate(fields, decisions) in this file.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
