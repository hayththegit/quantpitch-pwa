---
name: quantpitch-historical-analytics
description: Use when defining or implementing QuantPitch historical football metrics, club or match aggregates, comparisons, filters, charts, or methodology explanations.
---
# QuantPitch historical analytics

## Purpose
Present past football observations without letting readers mistake them for forecasts.

## Procedure
1. Define metric, source, competition, season/window, sample size and inclusion rules before calculation.
2. Separate source observations from calculations, proxies and missing values. Give derived metrics reproducible formulas.
3. Confirm filters do not mix competitions, seasons or incomparable provider definitions.
4. Explain limits from small samples, incomplete coverage and provider outages.
5. Use labels and chart titles that state the historical period. Avoid wording or visuals that imply future outcomes.
6. Test boundary dates, empty samples, missing metrics, competition isolation and arithmetic.
7. Link the output to methodology and source metadata.

## Exclusions
No predicted score, future-result probability, pre-match signal, recommendation, picks, odds, betting, stake or settlement. Observed xG is not a prediction.

## Acceptance
Readers can tell what was measured, when, for which sample and source; calculations reproduce in tests; missing coverage is visible; no interface implies a future result.
