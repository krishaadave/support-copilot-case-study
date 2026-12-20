#!/usr/bin/env python3
"""
Check that every query in ticket_triage.sql still runs against schema.sql.

It builds the assumed schema in an in-memory SQLite database, then executes each
named query with sample parameters. Empty tables return empty results, which is
exactly what a schema check needs: if a table or column has been renamed, or the
SQL has a syntax error, this fails loudly instead of rotting quietly in the repo.

This checks the SQL, not the company's numbers. No company data is here.

Run it:
  python3 sql/check_queries.py
"""
import os
import re
import sqlite3
import sys

HERE = os.path.dirname(os.path.abspath(__file__))

SAMPLE_PARAMS = {
    "start_date": "2026-01-01",
    "end_date": "2026-04-01",
    "slow_minutes": 30,
    "limit": 20,
}


def load_schema(conn):
    with open(os.path.join(HERE, "schema.sql"), encoding="utf-8") as fh:
        conn.executescript(fh.read())


def parse_queries(path):
    """Split the .sql file on '-- name:' markers into (name, sql) pairs."""
    with open(path, encoding="utf-8") as fh:
        text = fh.read()
    blocks = re.split(r"^--\s*name:\s*(\S+)\s*$", text, flags=re.M)
    queries = []
    # blocks[0] is the file header; then name, body, name, body, ...
    for i in range(1, len(blocks), 2):
        name = blocks[i]
        body = blocks[i + 1]
        body = "\n".join(line for line in body.splitlines() if not line.strip().startswith("--"))
        queries.append((name, body.strip().rstrip(";")))
    return queries


def main():
    conn = sqlite3.connect(":memory:")
    load_schema(conn)
    queries = parse_queries(os.path.join(HERE, "ticket_triage.sql"))
    if not queries:
        print("no queries found: check the '-- name:' markers")
        return 1

    failed = 0
    for name, sql in queries:
        try:
            rows = conn.execute(sql, SAMPLE_PARAMS).fetchall()
            print("OK    %-28s %d rows" % (name, len(rows)))
        except sqlite3.Error as exc:
            failed += 1
            print("FAIL  %-28s %s" % (name, exc))

    print()
    print("%d queries, %d failed" % (len(queries), failed))
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
