# Design

## Context

See `proposal.md` for motivation. The supplied workbook at
`data/raw/load_profiles.xlsx` is a blank template with three sheets:
`Load profiles` (3 metadata rows, 12 customer columns B-M, 122,588 15-minute
timestamps from 2023-01-01 00:15 to 2026-07-01 00:00, note in N2),
`Climate zone` (4 metadata rows including a `Unit` row, 21 weather columns in
7 climate zones A-G separated by blank spacer columns, aligned timestamps), and
`Explanations of the columns`. The timestamp sequence includes 12 repeated local
timestamps at the autumn clock change and 4 spring gaps. The existing loader in
`src/forecasting/data.py` parses the first three rows of `Load profiles` and
requires numeric-or-blank readings; `data/` is ignored by Git.

## Goals / Non-Goals

**Goals:**
- Produce a deterministic, clearly labelled synthetic stand-in workbook that
  mirrors both data sheets' structure and timestamp sequence.
- Keep generation testable with small synthetic fixtures, without requiring the
  partner template or sending any `data/` content to an AI provider.
- Keep synthetic outputs isolated from `data/raw/` and from Git.

**Non-Goals:**
- No statistical disclosure control of real observations (the template is blank).
- No forecasts, scores, model selection, business conclusions, or control-log
  findings derived from synthetic data.
- No modification of `load-data` requirements or of the existing loader.
- No resolution of the open forecasting decisions listed in `proposal.md`.

## Decisions

1. **Structural-only template inspection.** Open the template with
   `openpyxl` read-only mode and read only sheet names, the first 3-4 metadata
   rows, and column A timestamps. Never read measurement cells, and never open
   the template for writing. Reject unexpected layouts with a dedicated
   `SyntheticDataError`.
   *Alternative:* copy the template file then overwrite measurement cells in
   place; rejected because it risks accidental writes to `data/raw/` and carries
   partner metadata into the output silently.

2. **Build a fresh output workbook.** Create a new workbook, copy metadata rows
   verbatim (including units, zone labels, note text, and spacer columns),
   copy column A timestamps verbatim from the template (so DST duplicates and
   gaps are preserved), and write generated values only into identified
   measurement cells. Append a visible `SYNTHETIC DATA` notice to the
   `Explanations of the columns` sheet. Write to
   `data/synthetic/load_profiles_synthetic.xlsx` with a companion
   `load_profiles_synthetic.manifest.json` recording `synthetic: true`, seed,
   generator version, and structural summary (sheet names, row counts,
   timestamp range).
   *Alternative:* emit CSV files; rejected because downstream tooling expects
   the multi-sheet `.xlsx` layout.

3. **Seeded value model.** Use `numpy.random.default_rng(seed)` with pure,
   hand-checkable factor functions for diurnal shape, weekday/weekend effect,
   and annual seasonality:
   - Customer load (kW): customer-specific deterministic base scale and
     morning/evening peak shape, seasonal and weekday multipliers, mild
     autocorrelated noise, clamped to non-negative finite values and rounded to
     3 decimals.
   - Weather per zone: annual + diurnal temperature curve (°C), daylight-driven
     global radiation (W/m², zero outside daylight, non-negative), and
     non-negative wind (m/s), each with bounded seeded noise.
   - Round weather to 2 decimals; leave spacer columns blank.
   Separate factor functions allow independent hand checks (e.g. diurnal factor
   at a known hour) as required by `AGENTS.md`.
   *Alternative:* independent uniform random numbers per cell; rejected because
   it produces unusable, non-plausible series for workflow practice.

4. **Streaming generation.** Read template rows and write output rows in a
   streaming fashion (`read_only=True` for input, `write_only=True` for output)
   so ~4 million cells do not require large in-memory DataFrames. Tests operate
   on small fixture workbooks written with `openpyxl`, so full-size generation
   is not repeated in pytest.

5. **CLI entry point.** Add `python -m forecasting.synthetic` (or equivalent
   documented command) with `--template`, `--output`, and `--seed` options;
   default template `data/raw/load_profiles.xlsx`, default output under
   `data/synthetic/`, default fixed seed. Refuse any `--output` outside
   `data/synthetic/` or containing `raw` to enforce isolation.

## Risks / Trade-offs

- [Risk] Synthetic series are mistaken for measured partner data → Mitigation:
  `synthetic` in filename, manifest, in-workbook notice, documentation warning,
  and `data/` excluded from Git.
- [Risk] Large workbook generation is slow or memory-heavy → Mitigation:
  streaming read/write and per-row generation; no full workbook copy in memory.
- [Risk] Repeated DST timestamps and spring gaps break naive time indexing →
  Mitigation: mirror the template's timestamp sequence verbatim; DST
  disambiguation remains an unresolved user decision.
- [Risk] Template unit strings contain legacy replacement characters
  (`W/m?`, `?C`) → Mitigation: copy metadata verbatim; do not silently alter
  the schema in this change.
- [Risk] Plausible-looking synthetic values invite premature model selection →
  Mitigation: keep forecasting decisions unresolved and forbid reporting any
  scores or conclusions from synthetic data.

## Migration Plan

No changes to existing files under `data/` or to tracked behaviour. After
approval and implementation, run the generator once against the blank template
to create `data/synthetic/load_profiles_synthetic.xlsx`, verify the template
hash is unchanged, and run the compatibility check with `load_profiles` and
`require_observations`. Rollback: delete the generated files under
`data/synthetic/`; no tracked files are affected.

## Open Questions

None that affect the specs, approach, or task breakdown. The business question,
forecast target, horizon, split, missing-data/DST policy, model comparison, and
error measures remain deliberately unresolved user decisions.
