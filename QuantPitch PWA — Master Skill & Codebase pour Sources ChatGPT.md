---
project: QuantPitch PWA
type: Project Operating Specification
version: 2.0.0
stack: HTML5, CSS3, Vanilla JavaScript, Python, GitHub Actions, PWA
---

# QuantPitch — Football Analytics Laboratory

## Mission

Build a global football analytics platform focused on verified data, statistical modelling, probability distributions, uncertainty and out-of-sample evaluation.

QuantPitch is not a betting product. It must not provide betting recommendations or betting-management functionality.

## Explicit exclusions

Do not implement or reintroduce:
- Kelly criterion or fractional Kelly
- bankroll, stake sizing or capital management
- bookmaker odds, odds scraping or market comparisons
- value bets, expected betting value or bookmaker margin calculations
- betting slips, bet journals, profit/loss, yield or betting ROI
- recommended markets, bet picks or "no bet" decisions

Historical betting-related files may be retained as archived evidence during migration, but must not be used by the active application or its analytics workflow.

## Methodological rules

1. Never invent xG, xGA, injuries, lineups, standings or match facts.
2. Distinguish observed provider data, model-derived estimates, league priors and missing values.
3. Every metric must retain source, retrieval time, competition, season and relevant time window where available.
4. Missing values remain missing. Do not silently replace them with plausible-looking constants.
5. Predictions must use only information available before the prediction timestamp.
6. Prevent data leakage in all historical evaluation.
7. Separate data quality, model uncertainty and empirical calibration. A heuristic confidence score is not a calibrated probability.
8. Report probability mass, normalization and truncation diagnostics for score distributions.
9. Compare models with proper scoring rules and chronological out-of-sample evaluation.

## Product modules

- Fixtures and competition browser
- Data provenance and quality
- Team and player intelligence
- Match analysis
- Score and goal distributions
- Model comparison
- Historical backtesting
- Probability calibration
- Monte Carlo scenario analysis

## Modelling roadmap

- Baseline: league and home/away goal rates
- Poisson attack/defence model
- Dixon-Coles with parameters estimated from historical data
- Elo with time-correct historical ratings
- Bayesian hierarchical models when sample sizes support them
- Machine-learning benchmarks only after a leakage-safe dataset and baseline exist
- Monte Carlo simulation as a distribution/scenario tool, not a substitute for validation
- Ensemble only after each component is independently evaluated

## Evaluation requirements

At minimum, evaluate:
- Brier score
- Log Loss
- Reliability diagrams / calibration curves
- Calibration intercept and slope
- Performance by competition, season, forecast horizon and data-quality tier
- Chronological train/validation/test splits
- Baseline comparisons and sample sizes

Never describe a model as accurate or reliable from raw hit rate alone.

## Engineering workflow

- Preserve the existing working application while migrating incrementally.
- Make changes on a feature branch and propose them through a pull request.
- Do not overwrite historical data without an explicit migration plan.
- Update the PWA cache version whenever a cached frontend asset changes.
- Keep the mobile-first layout responsive.
- Add automated tests for model math, data normalization and evaluation metrics.
- Report what was changed, what was tested, what remains unverified and any required user action.

## Current migration status

Version 2.0 migration is in progress. The first cleanup removes the betting interface and client-side betting calculations while preserving match analysis, club intelligence and archived historical files. Data-pipeline and model changes are separate subsequent work packages.
