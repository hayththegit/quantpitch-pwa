# QuantPitch data contract — schema v2

## Principles

- Missing values are represented as JSON `null`; they are never replaced with guessed constants.
- Observed xG, shot-based proxies and league goal averages are distinct metrics.
- Every derived or observed metric must retain its source and sample size.
- Ambiguous club-name matches are rejected rather than assigned to the first fuzzy match.
- Historical form coverage and overall data quality are separate concepts.

## `matches.json`

The top-level object includes:

- `schema_version: 2`
- `updated_at`: UTC timestamp
- `source`: fixture feeds used
- `data_provenance`: source-level descriptions
- `stats_disclaimer`: metric semantics
- `competitions_summary`
- `matches`

### Match metric fields

| Field | Meaning |
|---|---|
| `home_xg`, `home_xga` | Understat historical home-venue xG/xGA per match for the home club |
| `away_xg`, `away_xga` | Understat historical away-venue xG/xGA per match for the away club |
| `league_home`, `league_away` | Observed home/away goals per match from Football-Data.co.uk results |
| `estimated_metrics` | Separate shot-based scoring proxy; explicitly not xG and not used as a substitute |
| `stats_mode` | `observed_understat`, `partial_observed_understat`, or `missing` |
| `data_provenance` | Fixture, team-metric, league-baseline and history source metadata, including seasons, sample counts and invalid-row counts |
| `quality_flags` | Machine-readable missing-data and low-sample warnings |
| `history_quality` / `data_quality` | Historical form coverage: `full`, `partial`, or `missing` |
| `overall_quality` | `complete` only when no quality flags remain; otherwise `partial_or_missing` |

A complete historical form sample requires at least five recent matches for each team. A full history label does not imply xG or league-baseline availability; the required numeric fields must still be checked separately.

### Quality flags

Current flags include:

- `home_observed_xg_missing`, `away_observed_xg_missing`
- `home_observed_xg_low_sample`, `away_observed_xg_low_sample`
- `league_home_baseline_missing`, `league_away_baseline_missing`, `league_baseline_source_partial`
- `home_history_missing`, `away_history_missing`
- `home_history_low_sample`, `away_history_low_sample`
- `history_matches_missing`, `history_enrichment_failed`
- `history_invalid_dates_present`, `history_invalid_scores_present`, `history_source_partial`, `history_schema_mismatch`

## Historical metrics and model parameters

- Understat xG/xGA are venue-specific averages from its historical match records. No league prior is blended into these values.
- Football-Data.co.uk shot-based proxy values are retained only under `estimated_metrics`; they are not xG.
- League baselines are observed goals-per-match rates and are not team xG.
- League Dixon-Coles `rho` is estimated only when at least 40 valid historical matches are available. Otherwise it remains `null`. The UI labels its documented `-0.08` model prior as provisional rather than as an observed league estimate.
- ClubElo values are labeled `clubelo`. Elo estimated from Football-Data.co.uk results is labeled `csv_history_estimate` and records its 1650 initialization prior. If neither source resolves a club, Elo remains `null`.

## `teams_intel.json`

The top-level object includes `schema_version: 2`, source descriptions, a quality summary, club profiles and league data.

- Missing Elo, adjusted PPM, goal averages, trend percentages and table statistics remain `null`.
- `quality_flags` identifies missing history and Elo.
- `quality_summary.elo_sources` counts ClubElo, CSV-derived estimates and unavailable ratings separately.
- Each club's `data_provenance.elo` records the source and, for CSV-derived ratings, the initialization prior.
- ESPN standings fields that are absent remain `null`; the UI renders them as `N/D`.

## Compatibility

Schema v2 adds metadata and retains the established numeric field names where possible. Existing schema-v1 snapshots may lack provenance and may contain legacy blended metrics. They should not be interpreted as schema-v2 observations; a successful data refresh is required to replace the old snapshot.