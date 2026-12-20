# Retrieval and prompting: how a ticket becomes a grounded draft

**Status: reconstructed.** This document describes the method the case study is
about, written up for publication on 20 December 2026 from the design work and
from the public demo. The production system, its prompt text and its vendor stack
are the company's and are not published. Where this document states a number, the
number is either the demo's own setting (and is marked as such) or a design rule,
never a measurement of production behaviour.

The runnable version of everything below is
[`retrieval/reference_retriever.py`](../retrieval/reference_retriever.py). Read
the code if you want the exact behaviour; read this if you want the reasoning.

## The shape of the flow

```
ticket  ->  record  ->  query  ->  passages  ->  draft  ->  release
            (PII      (terms,     (scored,      (fields,    (per-field
             removed)  category)   gated)        marked)     decisions)
```

Five stages, one gate. The gate is the point of the design: the copilot never
releases anything on its own.

---

## Stage 1: ticket to record

Input is what the helpdesk already holds for a ticket: subject, body, channel,
language, product line if the ticket carries one, and the category the queue put
it in.

Before anything else, customer data comes out. The query is built from the
*question*, not from the customer:

- email addresses, phone numbers, card-like digit strings and order or reference
  numbers are replaced with typed placeholders (`[email]`, `[phone]`, `[order]`),
  so they cannot be sent to a retrieval index or a model;
- greetings, signatures, ticket boilerplate and quoted reply chains are dropped;
- the remaining text is lowercased and whitespace-collapsed.

Nothing that identifies a customer survives stage 1. This matters twice: privacy,
and retrieval quality. An order number in a query is noise that pulls the scoring
towards passages that happen to mention numbers.

## Stage 2: record to query

The query is the customer's own words, plus the queue's category as a weak
signal, plus structured filters where the ticket carries them.

- **Terms.** Content words from the subject and body, stopword-filtered, crudely
  stemmed so that "damaged", "damage" and "damages" land on one term. The subject
  is included alongside the body: it is the agent's own one-line summary of the
  problem and usually the cleanest statement of it.
- **Category boost.** The queue's category maps to a short list of policy tags
  (for example `returns` maps to `return`, `refund`, `eligibility`). These are
  added as ordinary query terms, not as filters. The category is a hint, not an
  instruction: a mis-categorised ticket must still be able to retrieve the right
  passage from its own text, which is why it never narrows the search.
- **Filters.** Product line, region and customer type are filters where the
  ticket carries them, because a policy that does not apply to the product is
  worse than no policy.
- **No expansion from the model.** Query expansion at this stage invents words the
  customer did not use, and every invented word is a way to retrieve a plausible
  passage that does not answer the question. The demo does not expand queries and
  neither does the reference implementation.

Worked example, using the fictional corpus in this repo:

| | |
| --- | --- |
| Ticket subject | "Where is my refund? Order 5541209" |
| Ticket body | "I sent the boots back two weeks ago and still nothing on my card. Order 5541209." |
| After stage 1 | "where is my refund sent the boots back two weeks ago and still nothing on my card" |
| Query terms | `refund`, `sent`, `boot`, `back`, `week`, `still`, `noth`, `card` |
| Category | `refunds` -> boosted terms `refund`, `card`, `payment` |
| Filters | none carried |

## Stage 3: query to passages

The corpus is policy documents split into passages, one section each, each with an
id, a title, a section name, tags and body text. The index is a weighted term
count per passage.

**Weights (demo settings, kept in the reference implementation):** title x3,
section x2, tags x2, body x1. A term that appears in a title is a stronger signal
than a term that appears once in a long body.

**Score** for passage `d` and query terms `T`:

```
score(d) = sum over t in T of  idf(t) * min(count_d(t), 4)

idf(t) = ln(1 + N / df(t))
```

`idf` makes a term that appears in every passage nearly worthless, which is what
stops "order" or "delivery" from deciding the ranking on their own. `min(count, 4)`
stops one passage that repeats a term from winning on repetition alone.

**Gates, in this order.** These are the part that decides whether the copilot
answers or refuses, and they are deliberately blunt:

| Gate | Rule (demo settings) | What it prevents |
| --- | --- | --- |
| Enough words | at least 2 content words after stopword removal | a one-word question being matched to a passage by luck |
| Coverage | at least half of the query's content words appear somewhere in the corpus | answering a question the corpus does not cover |
| Score | top passage scores at least 2.0 | a weak match dressed up as an answer |
| Strong | top passage scores 4.0 or more, and matched at least 2 distinct terms | calling a thin match "strong" |

When any gate fails the copilot **does not draft**. The interface says which gate
failed and why, in the agent's language: "less than half of this question's
content words appear anywhere in the policy corpus, so the question is outside
what the corpus covers. Nothing is drafted."

That refusal is the most important behaviour in the system. A keyword match on one
incidental word produces an answer that looks finished and is unsupported, which
is worse for the agent than no answer at all. The case study's own limit section
says the same thing from the other side: the approval gate turns a wrong answer
into a slow one, and the refusal gate stops the wrong answer being written in the
first place.

**Top-k.** Three passages are shown, not one. The agent can see what was retrieved
and why, which is what makes the review real: two plausible passages that
disagree is information the agent needs before answering.

## Stage 4: passages to draft

The draft is assembled from the top usable passage, sentence by sentence, and each
piece carries its own status.

- A sentence is **grounded** when it shares at least one content term with the
  query. It carries the passage id and section as its citation.
- If the passage matched but no single sentence shares a term, the first sentence
  is still offered, marked **needs review**, with a note saying why.
- One field is always **needs review**: the order or account specifics the policy
  cannot supply (the delivery date that starts a return window, whether the item
  was final sale, the tracking status, the amount held). The corpus sets the rule;
  the order record holds the facts. This field is the difference between a draft
  and an answer.

Two rules make the marking honest:

1. **Per-field provenance, not per-answer.** One "grounded" label on a whole
   answer hides the one line that is not. Each field says where it came from, or
   says it came from nowhere.
2. **Editing drops the grounding.** The moment the agent edits a grounded field,
   it becomes needs review: the words are no longer the policy's words, so the
   citation no longer applies. The demo enforces this in the interface, and it is
   the reason the citation is worth anything.

## Stage 5: draft to release

Every field needs a decision from the agent before anything is released: accept,
edit, or escalate. Release is blocked while any field is undecided and while any
field is escalated. The gate is not a warning dialog; it is a state the draft
cannot leave without a person.

This is what "a support agent has to approve it" means in the case study, and it
is the one part of the design I would not trade for accuracy: an approval step
turns an error into a slow answer instead of a wrong one.

---

## The prompt specification

The production system used a model for the drafting step. The prompt text is the
company's and is not published; what follows is the specification the prompt had
to satisfy, written so the behaviour is reproducible without the text.

**Inputs handed to the model:** the customer's question after redaction, the
retrieved passages with their ids and sections, and nothing else. No customer
record, no order data, no conversation history.

**System instruction, in substance:**

```
You draft a support reply from the policy passages provided.

Rules:
1. Every statement in the draft must be supported by one of the passages.
2. Cite the passage id and section for each statement you write.
3. If the passages do not settle the question, say so and return no answer.
   Do not fill the gap from general knowledge.
4. Never state an order-specific fact (dates, amounts, tracking, eligibility for
   this customer). Those are marked NEEDS REVIEW for the agent to complete.
5. Do not promise, apologise on the company's behalf, or offer compensation.
6. Output JSON matching the schema below, one object per field.
```

**Output schema, in substance:**

```json
{
  "fields": [
    {
      "text": "string, the sentence the agent will send or edit",
      "status": "grounded | needs-review",
      "citation": "passage_id / section, or null",
      "note": "why this status, in the agent's language"
    }
  ],
  "retrieval": {"used": ["passage_id"], "refused": false, "reason": null}
}
```

**Decoding constraints.** Temperature 0 and a schema-constrained output, so the
shape cannot drift between runs and the same ticket does not get a different draft
each time. The model is not asked to decide whether to answer: the retrieval gates
already decided that, and a model that can override them is a model that can
answer an uncovered question.

**What is deliberately absent from the prompt:** the customer's name, the order
data, the agent's history with this customer, and any instruction to be helpful.
Helpfulness is what produces a confident answer with nothing behind it.

## What the demo does, what this spec says, and what production did

| Stage | Demo ([support-copilot-demo](https://github.com/krishaadave/support-copilot-demo)) | This specification | Production |
| --- | --- | --- | --- |
| Retrieval | weighted keyword scoring, IDF, gates | same design | semantic retrieval plus a reranker, gates kept |
| Drafting | sentence selection from the top passage | model, constrained to the passages, citations required | model, constrained output |
| Provenance | per field, citation shown | per field, citation required | per field |
| Refusal | refuses when coverage or score fails | refuses on the same conditions | refuses, and logs the refusal as a coverage gap |
| Release | per-field accept, edit or escalate | same | same, plus a weekly audit sample |

The difference that matters: the demo's drafting is extractive, so it cannot
hallucinate a sentence but it also cannot write a sentence the policy does not
already contain. The production path could write new sentences, which is why the
citation requirement and the refusal rule carry the weight they do.

## Tuning, and what each knob costs

- **Lower the score gate** and more tickets get a draft; more of those drafts are
  wrong. The gate is set where a wrong draft costs more than no draft.
- **Raise coverage** and the copilot refuses more often; refusal is a support
  ticket that a person answers the old way, so the cost is the time the tool was
  supposed to save.
- **Widen top-k** and the agent sees more candidates; past about five, the list
  stops being read.
- **Add query expansion** and recall improves on vocabulary mismatch; every
  invented term is a new way to retrieve the wrong passage.

None of these were tuned on production traffic by me. The settings above are the
ones the demo ships with, and the case study's limits section says plainly that
retrieval quality was settled with engineering on a 200-case set, not measured by
me against a live queue.

## What this design does not do

- It does not answer questions the corpus does not cover. That is the point.
- It does not decide order-specific facts. It cannot; it has no order data.
- It does not measure whether its answers were right after release. The approval
  gate reduces the risk; it does not measure the error rate. That is listed as a
  gap in the case study and it is still a gap.
- It does not improve the policy. It makes a missing or contradictory policy
  visible, as a refusal, which is the most useful thing it can do about one.
