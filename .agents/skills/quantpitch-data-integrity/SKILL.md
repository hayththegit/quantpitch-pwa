---
name: quantpitch-data-integrity
description: Use when changing QuantPitch football data collectors, source integrations, club identity matching, dataset schemas, provenance, freshness, or atomic snapshot publication.
---
# QuantPitch data integrity

## Purpose
Keep historical datasets accurate, traceable, explicit about missing data and safe to publish.

## Procedure
1. Read current schema, collector, provenance fields, source documentation and tests. Treat provider responses as untrusted and possibly incomplete.
2. Identify competition, season, time window, provider and retrieval timestamp.
3. Preserve source and method per metric; keep observed values distinct from proxies and derived aggregates.
4. Keep missing, invalid, ambiguous and unavailable data explicit. Never synthesize plausible values.
5. Use documented deterministic deduplication. Reject ambiguous club matches; do not chain aliases or merge distinct clubs.
6. Validate types, ranges, required metadata, uniqueness and coverage before publishing a snapshot.
7. Write snapshots atomically and leave the previous valid snapshot intact on failure.
8. Test success, malformed/empty payloads, provider outage, duplicates and ambiguous clubs.
9. Report status per source/league and affected records; HTTP success does not prove completeness.

## Boundaries
Use historical observations only. Do not add estimates of future outcomes, picks, odds or betting data. Do not delete archives or add paid providers without approval.

## Acceptance
Tests prove source facts survive transformation, ambiguous records are not misattributed, failures remain visible, metadata is preserved, and failed writes cannot expose partial files.
