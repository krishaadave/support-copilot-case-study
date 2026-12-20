# Support copilot case study: the bottleneck was policy lookup

Company name withheld. Every number in this write-up comes from my own records for this project. No revenue figures, customer names, quotes or policy text from the company are included.

## Summary

- Querying **600 support tickets in SQL** and interviewing **18 support agents** put one bottleneck ahead of everything else: agents lost time finding the right policy before they could answer.
- I built a **retrieval-augmented copilot** that drafts an answer from policy and requires a **support agent to approve it before anything reaches a customer**.
- The pilot ran with **25 users**. **19 of those 25 were still active at three months**, 76%.
- Median ticket handling time fell from **30 minutes to about 21**, a 9 minute drop, or roughly 30% lower.
- Retrieval quality was settled alongside engineering, and the evaluation set of **200 cases held 92% accuracy**, audited by the company's auditors. The method and its limits are stated below.

## Context

Support agents worked from a policy set that lived in documents, and the work was mostly answering the same kinds of questions with different order details. The team had a helpdesk, but no reliable way to get from a customer's question to the right policy passage quickly. Speed depended on whether the agent already knew where the answer lived.

That is a bad property for a support function: the quality of an answer depends on memory rather than on the policy.

## The diagnosis

I started with the tickets rather than with interviews alone, because tickets are what actually happened and interviews are what people remember happening.

- **600 support tickets, queried in SQL.** I looked at what the questions were about, how they were handled and where time went.
- **18 support-agent interviews.** I asked agents to walk through recent tickets and say where the time actually went.

Both pointed at the same step: **finding the right policy**. Agents knew what the customer needed; the cost was locating the passage that settled it, and then re-reading enough of it to be sure. The answer itself was rarely the hard part.

That combination mattered. The SQL said the pattern was general and not one team's habit, and the interviews said what the pattern felt like from inside the work.

## The hypothesis

If policy lookup is the expensive step, then a tool that retrieves the relevant policy and drafts an answer from it should cut handling time without taking the decision away from the agent.

Two constraints came out of the diagnosis and shaped the design:

1. **The draft has to be grounded.** An answer that cannot point at the policy it came from is worse than no draft, because it looks finished.
2. **A person has to approve it.** Support answers commit the company. The agent stays accountable for what the customer receives.

## What was built, and why it took that shape

A retrieval-augmented copilot. The agent enters the customer's question, the tool retrieves the policy passages that match, and it drafts an answer. The draft is marked up so the agent can see what came from policy and what still needs checking against the order record. The agent approves or edits, and only then does the answer go out.

Three decisions in that flow were deliberate:

- **Retrieval before generation.** The hard problem was finding the passage, so the retrieval step is visible rather than buried. Agents can see what the tool found and why.
- **Per-field provenance.** A whole answer marked "grounded" hides the one line that is not. Marking each field separately is what makes the review step real instead of ceremonial.
- **Approval as a gate, not a suggestion.** If the agent has to approve, the tool cannot quietly send. That keeps the failure mode a slow answer rather than a wrong one.

**Retrieval quality was settled alongside engineering**, because it is the part that decides whether the rest is useful. The evaluation set of 200 cases came out of that work.

## The pilot and what it showed

The pilot ran with **25 support users**.

| Measure | Result |
| --- | --- |
| Users in the pilot | 25 |
| Still active at three months | 19 of 25, 76% |
| Median ticket handling time, before | 30 minutes |
| Median ticket handling time, during the pilot | about 21 minutes |
| Change in median handling time | 9 minutes lower, roughly 30% |
| Evaluation set | 200 cases, 92% accuracy, audited by the company's auditors |

The 30% is arithmetic on the two medians: 9 divided by 30. It is a statement about the median, not about every ticket.

The three-month number is the one I weight most. A tool that gets used in week one and abandoned by week six is a demo, not a change in how the work happens. 76% still active at three months says the copilot survived contact with real queues.

## Reading the numbers honestly

- **92% on 200 cases, audited by the company's auditors.** The figure is on a 200-case set built with engineering, audited by the company's auditors, using their labelling and their scoring rule. Treat it as the company's own audited measurement, not as a benchmark from outside the company, and not as a guarantee about production traffic.
- **Median handling time is a median.** It says the middle ticket got faster. It says nothing about the slow tail, and the slow tickets are usually the expensive ones.
- **Nine minutes is an average effect across a pilot.** It is not a promise that every agent saves nine minutes, and it does not separate the effect of retrieval from the effect of a new tool in the hands of willing early users.
- **76% active is a usage measure, not a quality measure.** It shows the tool stayed in the workflow. It does not show the answers were better, only that agents kept choosing to use them.

## Limits

- **25 users, one support team, one policy set.** Small, and not a random sample of support work.
- **No control group in what I can show.** The handling-time change is a before and after, so a busy week, a policy change or a seasonal ticket mix could move it.

Company name withheld. Every number in this write-up comes from my own records for this project. No revenue figures, customer names, quotes or policy text from the company are included.

## Summary

- Querying **600 support tickets in SQL** and interviewing **18 support agents** put one bottleneck ahead of everything else: agents lost time finding the right policy before they could answer.
- I built a **retrieval-augmented copilot** that drafts an answer from policy and requires a **support agent to approve it before anything reaches a customer**.
- The pilot ran with **25 users**. **19 of those 25 were still active at three months**, 76%.
- Median ticket handling time fell from **30 minutes to about 21**, a 9 minute drop, or roughly 30% lower.
- Retrieval quality was settled alongside engineering, and the evaluation set of **200 cases held 92% accuracy**, audited by the company's auditors. The method and its limits are stated below.

## Context

Support agents worked from a policy set that lived in documents, and the work was mostly answering the same kinds of questions with different order details. The team had a helpdesk, but no reliable way to get from a customer's question to the right policy passage quickly. Speed depended on whether the agent already knew where the answer lived.

That is a bad property for a support function: the quality of an answer depends on memory rather than on the policy.

## The diagnosis

I started with the tickets rather than with interviews alone, because tickets are what actually happened and interviews are what people remember happening.

- **600 support tickets, queried in SQL.** I looked at what the questions were about, how they were handled and where time went.
- **18 support-agent interviews.** I asked agents to walk through recent tickets and say where the time actually went.

Both pointed at the same step: **finding the right policy**. Agents knew what the customer needed; the cost was locating the passage that settled it, and then re-reading enough of it to be sure. The answer itself was rarely the hard part.

That combination mattered. The SQL said the pattern was general and not one team's habit, and the interviews said what the pattern felt like from inside the work.

## The hypothesis

If policy lookup is the expensive step, then a tool that retrieves the relevant policy and drafts an answer from it should cut handling time without taking the decision away from the agent.

Two constraints came out of the diagnosis and shaped the design:

1. **The draft has to be grounded.** An answer that cannot point at the policy it came from is worse than no draft, because it looks finished.
2. **A person has to approve it.** Support answers commit the company. The agent stays accountable for what the customer receives.

## What was built, and why it took that shape

A retrieval-augmented copilot. The agent enters the customer's question, the tool retrieves the policy passages that match, and it drafts an answer. The draft is marked up so the agent can see what came from policy and what still needs checking against the order record. The agent approves or edits, and only then does the answer go out.

Three decisions in that flow were deliberate:

- **Retrieval before generation.** The hard problem was finding the passage, so the retrieval step is visible rather than buried. Agents can see what the tool found and why.
- **Per-field provenance.** A whole answer marked "grounded" hides the one line that is not. Marking each field separately is what makes the review step real instead of ceremonial.
- **Approval as a gate, not a suggestion.** If the agent has to approve, the tool cannot quietly send. That keeps the failure mode a slow answer rather than a wrong one.

**Retrieval quality was settled alongside engineering**, because it is the part that decides whether the rest is useful. The evaluation set of 200 cases came out of that work.

## The pilot and what it showed

The pilot ran with **25 support users**.

| Measure | Result |
| --- | --- |
| Users in the pilot | 25 |
| Still active at three months | 19 of 25, 76% |
| Median ticket handling time, before | 30 minutes |
| Median ticket handling time, during the pilot | about 21 minutes |
| Change in median handling time | 9 minutes lower, roughly 30% |
| Evaluation set | 200 cases, 92% accuracy, audited by the company's auditors |

The 30% is arithmetic on the two medians: 9 divided by 30. It is a statement about the median, not about every ticket.

The three-month number is the one I weight most. A tool that gets used in week one and abandoned by week six is a demo, not a change in how the work happens. 76% still active at three months says the copilot survived contact with real queues.

## Reading the numbers honestly

- **92% on 200 cases, audited by the company's auditors.** The figure is on a 200-case set built with engineering, audited by the company's auditors, using their labelling and their scoring rule. Treat it as the company's own audited measurement, not as a benchmark from outside the company, and not as a guarantee about production traffic.
- **Median handling time is a median.** It says the middle ticket got faster. It says nothing about the slow tail, and the slow tickets are usually the expensive ones.
- **Nine minutes is an average effect across a pilot.** It is not a promise that every agent saves nine minutes, and it does not separate the effect of retrieval from the effect of a new tool in the hands of willing early users.
- **76% active is a usage measure, not a quality measure.** It shows the tool stayed in the workflow. It does not show the answers were better, only that agents kept choosing to use them.

## Limits

- **25 users, one support team, one policy set.** Small, and not a random sample of support work.
- **No control group in what I can show.** The handling-time change is a before and after, so a busy week, a policy change or a seasonal ticket mix could move it.
- **The evaluation set is the team's own.** A 200-case set built by the people who built the retrieval is a reasonable engineering bar and a weak external one.
- **No customer satisfaction data.** Faster answers are only better if customers agree, and this write-up cannot show that.
- **No error analysis of released answers.** The approval gate reduces the risk of a wrong answer; it does not measure how often the draft was wrong before review.
- **No retention beyond three months.** 76% at three months is the edge of what I measured.
- **The policy corpus is not reproducible here.** It belongs to the company, which is why this study describes the shape of the work and not the content.

## What a real deployment would need next

1. **Retrieval evaluation in the deploy path.** A fixed set of questions with the passages that should come back, run on every change to the index or the corpus, with a pass bar.
2. **Policy ownership and versioning.** Every passage needs an owner and an effective date, or the tool will quote a retired policy with confidence.
3. **Citation coverage as a metric.** The share of draft fields that point at a live passage, tracked per week, because that is the number that predicts a bad release.
4. **A holdout.** A small share of tickets handled without the copilot, so the handling-time effect can be measured rather than inferred.
5. **Wrong-answer review.** A weekly sample of released answers scored against policy, so the approval gate is checked and not assumed.
6. **Escalation paths that are one click.** The tool has to make it easier to hand a case to a specialist than to guess.
7. **Privacy handling.** Questions carry personal data, so redaction before retrieval, retention rules and access control on the logs.
8. **Agent onboarding.** The tool changes how the work is done, and the first two weeks decide whether it stays.

## The demo in this account

There is a working demo at [support-copilot-demo](https://github.com/krishaadave/support-copilot-demo), with a live version at [krishaadave.github.io/support-copilot-demo](https://krishaadave.github.io/support-copilot-demo/).

It is a **reconstruction built to show the workflow**, not the production system. Its policy corpus is fictional, its retrieval is keyword scoring rather than the production stack, and it is not connected to any company data. It exists to make the review gate and the grounded versus needs-review marking something you can click, not to stand in for the pilot described above.

## Method notes

- Ticket analysis: SQL over 600 support tickets.
- Interviews: 18 support agents.
- Pilot: 25 support users, three months of activity data.
- Handling time: median minutes per ticket, before and during the pilot.
- Evaluation: 200-case set, 92% accuracy, audited by the company's auditors, method as described above.

The demo that goes with this study: [support-copilot-demo](https://github.com/krishaadave/support-copilot-demo), live at [krishaadave.github.io/support-copilot-demo](https://krishaadave.github.io/support-copilot-demo/).
