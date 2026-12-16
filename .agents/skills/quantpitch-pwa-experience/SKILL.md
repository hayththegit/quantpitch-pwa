---
name: quantpitch-pwa-experience
description: Use when changing QuantPitch's vanilla JavaScript PWA interface, match or club journeys, responsive behavior, accessibility, offline cache, metadata, or share cards.
---
# QuantPitch PWA experience

## Purpose
Make historical football information easy to find, understand and use on mobile and desktop.

## Procedure
1. Inspect HTML, CSS, JavaScript modules, manifest, service worker and browser tests.
2. Preserve the lightweight vanilla JavaScript architecture unless a scoped requirement justifies change.
3. Design loading, empty, stale, unavailable, error and recovery states; distinguish missing from zero.
4. Keep metric labels, dates, source, sample and descriptive-only boundary near the data.
5. Support keyboard use, semantic structure, readable contrast, reduced motion and small screens.
6. For data/cache changes, version the service-worker cache and verify stale snapshots cannot persist silently.
7. For SEO/share work, use stable canonical URLs and accurate historical metadata.
8. Add or update browser tests for affected journeys and inspect the final diff.

## Exclusions
No forecast or betting UI. Do not collect user data or add third-party tracking without explicit approval. No paid assets or dependencies without approval.

## Acceptance
The target journey works on mobile and desktop, has accessible controls and clear recovery states, displays provenance and time windows, and does not imply future outcomes.
