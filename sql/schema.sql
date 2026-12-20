-- Schema the ticket-triage queries assume.
--
-- STATUS: assumed, reconstructed for publication on 20 December 2026. The pilot
-- ran on the company's own helpdesk and warehouse. That schema is not published,
-- and the table and column names below are mine. What is faithful is the shape:
-- a ticket, its events, the policy set split into passages, the drafts the copilot
-- produced, the fields inside each draft, and the decision an agent made on each
-- field. The queries in ticket_triage.sql are written against this shape.
--
-- Two kinds of column are marked DERIVED. In the pilot's warehouse they were
-- computed by the ETL from timestamps. Here they are plain columns so the queries
-- stay portable and can be checked with SQLite (see check_queries.py). The
-- definitions are stated where they appear, so the arithmetic is not hidden.
--
-- Nothing in this file is a claim about the company's real schema.

PRAGMA foreign_keys = ON;

CREATE TABLE agents (
    agent_id     TEXT PRIMARY KEY,
    team_id      TEXT,
    started_at   TEXT
);

CREATE TABLE tickets (
    ticket_id                TEXT PRIMARY KEY,
    created_at               TEXT NOT NULL,          -- ISO 8601
    resolved_at              TEXT,                   -- NULL while open
    first_response_at        TEXT,
    week_start               TEXT,                   -- DERIVED: Monday of the week the ticket was created
    minutes_to_first_response INTEGER,               -- DERIVED: first_response_at - created_at, in minutes
    minutes_to_resolution    INTEGER,                -- DERIVED: resolved_at - created_at, in minutes, NULL while open
    category                 TEXT,
    channel                  TEXT,                   -- email, chat, phone, social
    product_line             TEXT,
    region                   TEXT,
    customer_type            TEXT,                   -- new, returning, business
    status                   TEXT,                   -- new, open, pending_customer, resolved, closed
    agent_id                 TEXT REFERENCES agents(agent_id),
    escalated                INTEGER DEFAULT 0,
    reopened_count           INTEGER DEFAULT 0
);

CREATE TABLE ticket_events (
    event_id   TEXT PRIMARY KEY,
    ticket_id  TEXT NOT NULL REFERENCES tickets(ticket_id),
    at         TEXT NOT NULL,
    kind       TEXT NOT NULL,                        -- created, first_response, note, escalated, resolved, reopened
    actor      TEXT
);

CREATE TABLE policy_documents (
    document_id  TEXT PRIMARY KEY,
    title        TEXT,
    owner        TEXT,
    effective_from TEXT,
    retired_at   TEXT
);

CREATE TABLE policy_passages (
    passage_id    TEXT PRIMARY KEY,
    document_id   TEXT REFERENCES policy_documents(document_id),
    title         TEXT,
    section       TEXT,
    category      TEXT,                              -- the queue category this passage is written for
    text          TEXT,
    owner         TEXT,                              -- who has to keep this passage current
    effective_from TEXT,
    retired_at    TEXT                               -- NULL while live
);

CREATE TABLE copilot_drafts (
    draft_id        TEXT PRIMARY KEY,
    ticket_id       TEXT NOT NULL REFERENCES tickets(ticket_id),
    created_at      TEXT NOT NULL,
    agent_id        TEXT,
    refused         INTEGER DEFAULT 0,               -- 1 when a retrieval gate stopped the draft
    refusal_reason  TEXT,                            -- too-short, uncovered, no-score
    top_passage_id  TEXT,
    confidence      TEXT,                            -- strong, partial, none
    released_at     TEXT                             -- NULL until the agent released it
);

CREATE TABLE draft_fields (
    draft_id             TEXT NOT NULL REFERENCES copilot_drafts(draft_id),
    field_index          INTEGER NOT NULL,
    created_at           TEXT NOT NULL,
    status               TEXT NOT NULL,              -- grounded, needs-review
    citation_passage_id  TEXT REFERENCES policy_passages(passage_id),
    edited               INTEGER DEFAULT 0,
    PRIMARY KEY (draft_id, field_index)
);

CREATE TABLE draft_decisions (
    draft_id      TEXT NOT NULL REFERENCES copilot_drafts(draft_id),
    field_index   INTEGER NOT NULL,
    decision      TEXT NOT NULL,                     -- accept, edit, escalate
    decided_at    TEXT NOT NULL,
    PRIMARY KEY (draft_id, field_index)
);

-- One row per ticket, with the draft outcome attached. Every triage query reads
-- this view, so "was this ticket handled with a draft" is answered in one place.
CREATE VIEW v_ticket_metrics AS
SELECT
    t.ticket_id,
    t.created_at,
    t.week_start,
    t.category,
    t.channel,
    t.product_line,
    t.region,
    t.customer_type,
    t.status,
    t.agent_id,
    t.escalated,
    t.reopened_count,
    t.minutes_to_first_response,
    t.minutes_to_resolution,
    CASE WHEN d.draft_id IS NULL THEN 0 ELSE 1 END AS handled_with_draft,
    d.refused,
    d.refusal_reason,
    d.confidence,
    d.top_passage_id
FROM tickets t
LEFT JOIN copilot_drafts d ON d.ticket_id = t.ticket_id;
