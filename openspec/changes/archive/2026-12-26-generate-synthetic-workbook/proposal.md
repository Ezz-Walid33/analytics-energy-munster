# Proposal

## Why

The supplied workbook is a blank schema template (both data sheets have empty
measurement cells), so the project cannot exercise its loading, weather-join,
and forecasting workflow. The user wants an obfuscated stand-in dataset with
the same two-sheet layout. Because no real observations are present, the
stand-in must be fabricated synthetic data that is reproducibly generated and
clearly labelled, never mistaken for measured values.

## What Changes

- Add a seeded synthetic workbook generator that reads only structural metadata
  (sheet names, metadata rows, column layout, and the timestamp column) from the
  template and writes a new, clearly labelled synthetic workbook under
  `data/synthetic/`, leaving `data/raw/load_profiles.xlsx` unchanged.
- Mirror the template's `Load profiles` and `Climate zone` sheets: metadata rows,
  12 customer columns, 21 weather columns grouped by climate zones A-G, spacer
  columns, and the exact 15-minute timestamp sequence including repeated local
  DST timestamps and spring gaps.
- Generate plausible synthetic load (kW) and weather (W/m², °C, m/s) values with
  diurnal/seasonal structure, deterministic reproducibility from a fixed seed,
  and explicit synthetic provenance (filename + manifest).
- Add focused pytest tests using small synthetic fixtures, and update
  `docs/traceability.md`.

## Capabilities

### New Capabilities
- `synthetic-data`: Generating a clearly labelled, deterministic synthetic
  workbook that mirrors the supplied template's two data sheets without reading
  or altering partner data, for obfuscated analysis workflow development.

### Modified Capabilities
- None. `load-data` requirements are unchanged; the generated workbook is
  expected to be compatible with the existing loader.

## Impact

- New production module in `src/forecasting/` (synthetic generation) and tests
  in `tests/`.
- New ignored outputs under `data/synthetic/`; no changes to `data/raw/`.
- `docs/data-dictionary.md` and `docs/traceability.md` updated to document the
  synthetic stand-in and forbid treating it as measured data, forecasts, or
  evaluation results.
- Dependencies: existing `openpyxl`, `pandas`, and `numpy` from `requirements.txt`.

## Unresolved user decisions (out of scope for this change)

The business question, forecast target(s), customer/aggregation scope, forecast
horizon, chronological train/test split, treatment of missing intervals and DST
ambiguity, candidate baselines/models, and error measures remain open and MUST
NOT be inferred from synthetic values or selected after seeing scores.
