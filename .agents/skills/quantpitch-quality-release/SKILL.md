---
name: quantpitch-quality-release
description: Use when changing QuantPitch tests, CI/CD, GitHub Actions, Pages deployment, release readiness, data sync automation, rollback, or production verification.
---
# QuantPitch quality and release

## Purpose
Establish evidence that a change is safe before it is proposed for publication.

## Procedure
1. Read workflows, branch state, PR dependencies and release constraints.
2. Define checks for changed surfaces: unit, static, schema and browser validation where relevant.
3. Keep CI on isolated branches. Validate data sync before publication and deploy Pages only from a verified main commit.
4. Inspect triggers and permissions, including token event behavior and workflow_run conditions.
5. Verify YAML, job conditions, checked-out SHA and artifact/source identity.
6. Review the diff independently, rerun required checks after changes, then inspect CI.
7. After an authorized deployment, verify URL, version/data freshness, key journeys and rollback.

## Permission boundary
A green check is evidence, not permission. Never merge, deploy, rerun production workflows, alter secrets or publish without explicit owner approval when users or cost may be affected.

## Acceptance
Report exact branch/commit, files, check names and outcomes, deployment evidence when authorized, rollback steps and unresolved risks. Keep the block open if required evidence is unavailable.
