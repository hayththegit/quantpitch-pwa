# Chronological backtesting and probability evaluation

## Scope and status

The `scripts/backtest.py` tool evaluates a **transparent rolling venue-adjusted Poisson benchmark** from completed match goals. It is deliberately marked `production_model: false`: the current application does not yet expose a versioned, per-fixture probability forecast that can be evaluated directly. These benchmark scores must not be presented as the performance of the production application model.

The benchmark is analytical only. It contains no odds, staking, bankroll, market selection, betting recommendation or profit metric.

A second tool, `scripts/dixon_coles_backtest.py`, replays the probability formula implemented in `public/app.js` against historical Understat match histories. It is a formula replay with reconstructed point-in-time inputs, not an archive of forecasts captured live. It uses rolling venue-specific xG/xGA averages and only prior results when rebuilding each fixture's inputs. The historical league-goal baseline and rho are reconstructed from prior Understat results; this intentionally differs from the current UI's aggregate Football-Data input source to prevent future-result leakage. The tool supports Understat's five covered European leagues.

## Input

The command accepts one or more Football-Data-style CSV files with date, home team, away team and full-time score columns. Supported column aliases include:

- Date: `Date` or `date`
- Home: `HomeTeam` or `Home`
- Away: `AwayTeam` or `Away`
- Home goals: `FTHG` or `HG`
- Away goals: `FTAG` or `AG`

Invalid dates, missing team names, negative/fractional/non-finite scores and self-fixtures are rejected. Exact duplicate fixtures are counted and reduced to one record. If duplicate rows for the same fixture disagree on the score, the entire fixture key is excluded rather than choosing one result; conflicts are reported. Input files are read locally; the evaluator makes no network requests.

## Forecast protocol

- Expanding-window evaluation, independently for each competition.
- Fixtures are sorted chronologically.
- A fixture is forecast only after at least 20 prior competition matches and at least five prior home-venue matches for the home team and five prior away-venue matches for the away team. These thresholds are configurable.
- All fixtures sharing a calendar date are forecast before any result from that date is added to history. This conservative rule prevents same-day leakage when kickoff times are unavailable.
- League baselines and team venue rates use only prior completed results.
- Team rates are shrunk toward the prior league scoring average using a documented five-match prior.
- Expected goals are generated from a transparent independent Poisson baseline and converted to home/draw/away probabilities. Goal probabilities are truncated at the configured grid maximum and renormalized.
- Competition histories are isolated. No cross-competition pooling is performed.
- The report includes competition-level, calendar-year and competition-plus-calendar-year breakdowns. The year grouping is explicitly a calendar-year grouping, not a claim about each league's actual season boundaries.

## Metrics

- Multiclass Brier score: mean per-match sum of squared errors across home/draw/away classes. Lower is better.
- Log Loss: mean negative natural logarithm of the probability assigned to the observed outcome. Lower is better.
- Accuracy: share of forecasts whose most likely outcome matched the observed outcome. It is supplementary and not a calibration measure.
- Reliability bins: predicted versus observed frequency for each outcome class.
- Calibration intercept and slope: one-vs-rest logistic diagnostic fit over held-out forecasts. Ideal values are 0 and 1 respectively. These fitted diagnostics do not modify forecast probabilities.

Calibration diagnostics are withheld when fewer than 20 predictions exist or only one outcome class is observed. Reliability bins with no observations return null rates, not zero.

## Usage

```bash
python scripts/backtest.py --input data/E0.csv --competition "Premier League" --output reports/premier-league-backtest.json
```

For several competitions, pass multiple files; each filename stem becomes its competition label:

```bash
python scripts/backtest.py --input data/E0.csv data/SP1.csv data/D1.csv --output reports/backtest.json
```

Optional thresholds: `--min-league-matches`, `--min-team-venue-matches`, and `--prior-matches`.

The command exits with status 2 when no fixture can be forecast, while still writing a report explaining coverage and skip reasons. This avoids treating an empty evaluation as a successful model assessment.

## Dixon-Coles formula replay

Run the application's probability formula against one or more historical Understat league seasons:

```bash
python scripts/dixon_coles_backtest.py --league EPL --season 2024 2025 --output reports/dixon-coles-epl.json
```

Supported league codes: `EPL`, `La_liga`, `Bundesliga`, `Serie_A`, `Ligue_1`. Season values are Understat season-start years (for example, `2024` means 2024/25). Each league-season is evaluated independently.

For each fixture, the replay uses only earlier dates: prior home/away team xG and xGA averages, prior observed home/away goal averages, and rho estimated from up to 450 prior results. When rho cannot be estimated, it uses the same provisional -0.08 prior displayed by the application. Same-date fixtures are all forecast before any same-date result or xG is added to history.

The output marks `forecast_archive_available: false`. This is a historical reconstruction of the current formula, not proof of how a live forecast actually behaved at the time. The current UI's league-goal source and aggregation differ from the point-in-time Understat replay; the report documents that difference instead of hiding it.

## Interpretation and limitations

The goals-only benchmark is not the application's production forecast. The Dixon-Coles replay mirrors the current frontend probability formula, but reconstructs its historical inputs and therefore is not a bit-for-bit replay of archived live predictions. It assumes match outcomes are available as completed historical records and has no kickoff-time precision, so the same-date exclusion is intentional. It is sensitive to source coverage, competition identity, name consistency and season length. Comparisons across competitions should always show sample size and source coverage.

Before evaluating a future production model, that model must emit immutable per-fixture forecasts with forecast timestamp, model/version, input cutoff, feature provenance and probabilities recorded before kickoff. Those archived forecasts should be evaluated using the same Brier, Log Loss and calibration framework; forecasts must never be reconstructed using post-match or current-state data.
