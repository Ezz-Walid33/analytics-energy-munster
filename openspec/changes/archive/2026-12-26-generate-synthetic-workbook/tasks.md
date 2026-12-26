# Tasks

## 1. Structural-only template inspection

- [x] 1.1 Add `SyntheticDataError` and a structural reader in
      `src/forecasting/synthetic.py` that reads only sheet names, metadata rows,
      column positions, and column A timestamps using read-only mode; verify
      with `tests/test_synthetic.py::test_reads_structure_without_reading_measurement_cells`
      using a small synthetic fixture with sentinel measurement cells and an
      unchanged template hash.
- [x] 1.2 Reject unexpected sheet names, headers, or timestamp layouts; verify
      with `tests/test_synthetic.py::test_rejects_unexpected_template_layout`.

## 2. Deterministic synthetic value model

- [x] 2.1 Implement pure diurnal, weekday, and seasonal factor functions; verify
      with `tests/test_synthetic.py::test_factors_match_hand_calculated_values`
      checking independently hand-computed outputs at known hours/dates.
- [x] 2.2 Implement seeded customer load (kW) and per-zone weather (W/m², °C,
      m/s) series generation; verify with
      `tests/test_synthetic.py::test_seeded_values_are_reproducible_and_seed_sensitive`
      and `tests/test_synthetic.py::test_values_respect_units_and_physical_bounds`
      including night-time zero radiation, non-negative load/wind, plausible
      temperature, and blank spacer columns.

## 3. Workbook generation, provenance, and CLI

- [x] 3.1 Write a fresh workbook mirroring both data sheets' metadata, headers,
      spacer columns, and exact timestamp sequence (including repeated DST
      timestamps and gaps), plus a visible synthetic notice in the explanatory
      sheet; verify with
      `tests/test_synthetic.py::test_generated_workbook_mirrors_template_structure`
      and `tests/test_synthetic.py::test_template_measurement_cells_do_not_affect_output`.
- [x] 3.2 Emit a manifest under `data/synthetic/` recording `synthetic: true`,
      seed, generator version, and structural summary, and refuse outputs
      outside `data/synthetic/`; verify with
      `tests/test_synthetic.py::test_manifest_labels_synthetic_provenance` and
      `tests/test_synthetic.py::test_refuses_output_outside_synthetic_directory`.
- [x] 3.3 Add `python -m forecasting.synthetic` with `--template`, `--output`,
      and `--seed` options and document the synthetic stand-in in
      `docs/data-dictionary.md`; verify with
      `tests/test_synthetic.py::test_cli_writes_synthetic_output_with_seed` and
      by reading the updated documentation section.

## 4. Compatibility, evidence, and review

- [x] 4.1 Confirm the generated workbook works with the existing loader and
      observation guard; verify with
      `tests/test_synthetic.py::test_existing_loader_accepts_synthetic_workbook`.
- [x] 4.2 Add every `synthetic-data` requirement/scenario to
      `docs/traceability.md`, then run `python -m pytest -q`,
      `openspec validate --all --strict`, and review `git diff`.

## Workflow follow-up

- Generate the full-size synthetic workbook once from the blank template and
  confirm `data/raw/load_profiles.xlsx` is unchanged by hash comparison.
- Present the result and `docs/control-log.md` entry for user review; do not
  archive the change, commit, or push without approval.
