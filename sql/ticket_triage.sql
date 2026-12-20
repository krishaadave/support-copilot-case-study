-- Ticket triage queries.
--
-- STATUS: reconstructed for publication on 20 December 2026. These are the
-- questions the SQL asked of the 600-ticket sample, rewritten against the assumed
-- schema in schema.sql. The company's own queries and its real numbers are not
-- published.
--
-- Every query is parameterised. Named parameters are written :like_this, which is
-- the syntax both SQLite and PostgreSQL drivers accept, and every query is checked
-- by check_queries.py so a renamed column cannot rot here silently.
--
-- The first four queries are the ones that decided the project: where the volume
-- is, whether the cost is lookup or waiting, which tickets the copilot could take,
-- and which questions the policy set does not cover.

-- name: volume_and_handling_time
-- question: which categories dominate the queue, and how long do they take?
-- params: :start_date, :end_date, :slow_minutes
SELECT
    m.category,
    COUNT(*)                                                            AS tickets,
    ROUND(AVG(m.minutes_to_resolution), 1)                              AS avg_minutes_to_resolution,
    SUM(CASE WHEN m.minutes_to_resolution > :slow_minutes THEN 1 ELSE 0 END) AS tickets_over_slow_bar,
    ROUND(100.0 * SUM(CASE WHEN m.minutes_to_resolution > :slow_minutes THEN 1 ELSE 0 END) / COUNT(*), 1) AS pct_over_slow_bar
FROM v_ticket_metrics m
WHERE m.created_at >= :start_date
  AND m.created_at <  :end_date
GROUP BY m.category
ORDER BY tickets DESC;

-- name: where_the_time_goes
-- question: is the cost in finding the answer (first response) or in waiting
-- afterwards? A large gap after first response points at the customer or a
-- specialist queue, not at policy lookup.
-- params: :start_date, :end_date
SELECT
    m.category,
    COUNT(*)                                                             AS tickets,
    ROUND(AVG(m.minutes_to_first_response), 1)                           AS avg_first_response_min,
    ROUND(AVG(m.minutes_to_resolution), 1)                               AS avg_resolution_min,
    ROUND(AVG(m.minutes_to_resolution) - AVG(m.minutes_to_first_response), 1) AS avg_minutes_after_first_response
FROM v_ticket_metrics m
WHERE m.created_at >= :start_date
  AND m.created_at <  :end_date
GROUP BY m.category
ORDER BY avg_minutes_after_first_response DESC;

-- name: copilot_candidate_pool
-- question: how many tickets sit in a category that already has a live policy
-- passage and were handled without a draft? That is the pool the copilot could
-- take, and the size of the opportunity before any effect is claimed.
-- params: :start_date, :end_date
SELECT
    m.category,
    m.channel,
    COUNT(*) AS tickets_without_a_draft
FROM v_ticket_metrics m
WHERE m.created_at >= :start_date
  AND m.created_at <  :end_date
  AND m.handled_with_draft = 0
  AND EXISTS (
        SELECT 1 FROM policy_passages p
        WHERE p.category = m.category AND p.retired_at IS NULL
  )
GROUP BY m.category, m.channel
ORDER BY tickets_without_a_draft DESC;

-- name: coverage_gaps
-- question: which questions did the copilot refuse, and why? A refusal is the
-- copilot telling you which policy is missing, which is the most useful thing it
-- can say about the corpus.
-- params: :start_date, :end_date
SELECT
    m.refusal_reason,
    m.category,
    COUNT(*) AS refusals
FROM v_ticket_metrics m
WHERE m.refused = 1
  AND m.created_at >= :start_date
  AND m.created_at <  :end_date
GROUP BY m.refusal_reason, m.category
ORDER BY refusals DESC;

-- name: draft_field_decisions
-- question: what did agents do with the drafts field by field? A high edit rate on
-- grounded fields means the retrieval is finding the right passage and the draft
-- is wording it badly; a high escalate rate means the passage is wrong.
-- params: :start_date, :end_date
SELECT
    f.status,
    d.decision,
    COUNT(*) AS fields
FROM draft_fields f
LEFT JOIN draft_decisions d
       ON d.draft_id = f.draft_id AND d.field_index = f.field_index
WHERE f.created_at >= :start_date
  AND f.created_at <  :end_date
GROUP BY f.status, d.decision
ORDER BY fields DESC;

-- name: top_cited_passages
-- question: which passages carry the load? Each of these needs an owner and an
-- effective date, because a retired passage quoted with confidence is the worst
-- failure mode this tool has.
-- params: :start_date, :end_date, :limit
SELECT
    f.citation_passage_id,
    p.title,
    p.section,
    p.owner,
    COUNT(*) AS citations
FROM draft_fields f
JOIN policy_passages p ON p.passage_id = f.citation_passage_id
WHERE f.status = 'grounded'
  AND f.created_at >= :start_date
  AND f.created_at <  :end_date
GROUP BY f.citation_passage_id, p.title, p.section, p.owner
ORDER BY citations DESC
LIMIT :limit;

-- name: weekly_draft_use
-- question: how much of the queue actually ran through the copilot, week by week?
-- This is the denominator for any adoption claim, and it is the first thing to
-- check before believing a handling-time change.
-- params: :start_date, :end_date
SELECT
    m.week_start,
    COUNT(*)                                        AS tickets,
    SUM(m.handled_with_draft)                       AS tickets_with_a_draft,
    ROUND(100.0 * SUM(m.handled_with_draft) / COUNT(*), 1) AS pct_with_a_draft
FROM v_ticket_metrics m
WHERE m.created_at >= :start_date
  AND m.created_at <  :end_date
GROUP BY m.week_start
ORDER BY m.week_start;

-- name: open_tickets_by_status
-- question: what is stuck, and where? Reopened tickets are separated because a
-- reopened ticket is a wrong answer that came back, which is the failure a
-- handling-time metric hides.
-- params: :start_date
SELECT
    m.category,
    m.status,
    COUNT(*)                                             AS tickets,
    SUM(CASE WHEN m.reopened_count > 0 THEN 1 ELSE 0 END) AS reopened
FROM v_ticket_metrics m
WHERE m.status <> 'resolved'
  AND m.created_at >= :start_date
GROUP BY m.category, m.status
ORDER BY tickets DESC;

-- name: agent_load
-- question: who carried the queue? Read this before reading any before-and-after
-- handling time, because a change in who was on shift moves the average on its own.
-- params: :start_date, :end_date, :limit
SELECT
    m.agent_id,
    COUNT(*)                                              AS tickets,
    ROUND(AVG(m.minutes_to_resolution), 1)                AS avg_minutes_to_resolution,
    SUM(CASE WHEN m.escalated = 1 THEN 1 ELSE 0 END)      AS escalated
FROM v_ticket_metrics m
WHERE m.created_at >= :start_date
  AND m.created_at <  :end_date
  AND m.agent_id IS NOT NULL
GROUP BY m.agent_id
ORDER BY tickets DESC
LIMIT :limit;

-- name: escalation_by_category
-- question: which categories need a specialist? A high escalation rate is a
-- candidate for a policy fix, not for more retrieval.
-- params: :start_date, :end_date
SELECT
    m.category,
    COUNT(*)                                                    AS tickets,
    SUM(CASE WHEN m.escalated = 1 THEN 1 ELSE 0 END)            AS escalated,
    ROUND(100.0 * SUM(CASE WHEN m.escalated = 1 THEN 1 ELSE 0 END) / COUNT(*), 1) AS pct_escalated
FROM v_ticket_metrics m
WHERE m.created_at >= :start_date
  AND m.created_at <  :end_date
GROUP BY m.category
ORDER BY pct_escalated DESC;
