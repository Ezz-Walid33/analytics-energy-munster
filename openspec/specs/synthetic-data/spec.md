# synthetic-data Specification

## Purpose

Fabricate a clearly labelled, reproducible synthetic version of the blank
workbook template so the analysis workflow can be exercised without partner
measurements or misrepresenting generated values as real observations.

## Requirements

### Requirement: Mirror the template layout without modifying it

The system SHALL generate a workbook with the same worksheet names, metadata
rows, column headers, numeric column positions, and exact timestamp sequence as
the supplied template. It SHALL NOT modify the template or use its measurement
cells as input.

#### Scenario: Both data sheets match template structure

- **WHEN** the generator is run against a template with the documented
  `Load profiles` and `Climate zone` sheets
- **THEN** the generated workbook has the same worksheet names, metadata rows,
  column headers, and numeric column positions
- **AND** the timestamp sequence of both data sheets matches the template
  exactly, including repeated local DST timestamps and spring gaps
- **AND** the existing load-profile loader reads the generated workbook without
  a layout error

#### Scenario: Template is never altered or used as a data source

- **WHEN** template measurement cells are populated with arbitrary sentinel
  values before generation
- **THEN** the template file hash is unchanged after generation succeeds or fails
- **AND** the generated numeric values are identical to those produced from a
  blank template with the same seed

### Requirement: Generate deterministic, physically plausible synthetic values

The system SHALL produce reproducible synthetic load and weather readings from
a fixed seed, confined to documented units and exhibiting diurnal and seasonal
variation without copying real measurements.

#### Scenario: Reproducibility from a fixed seed

- **WHEN** generation runs twice with the same seed and template structure
- **THEN** every generated numeric cell is identical across the two outputs
- **AND** running with a different seed changes the generated numeric values

#### Scenario: Values respect units and physical bounds

- **WHEN** the generated workbook is inspected
- **THEN** every customer load reading is a finite, non-negative kW value with
  diurnal and seasonal variation
- **AND** global radiation is finite, non-negative W/m², zero during night-time
  intervals and positive during daylight intervals
- **AND** temperature (°C) and wind (m/s) readings are finite and within
  physically plausible ranges
- **AND** spacer columns between weather zones remain blank

### Requirement: Isolate and label synthetic outputs

The system SHALL write generated data only under `data/synthetic/` with
`synthetic` in the filename, accompanied by a provenance manifest and an
in-workbook notice stating that values are fabricated.

#### Scenario: Synthetic output and provenance

- **WHEN** generation completes
- **THEN** the workbook is written under `data/synthetic/` with `synthetic` in
  its filename
- **AND** a companion manifest records synthetic status, seed, generator
  version, and structural summary of the template
- **AND** the workbook's explanatory sheet contains a visible synthetic-data
  notice
- **AND** no file under `data/raw/` is created or modified

#### Scenario: Downstream loader accepts synthetic observations

- **WHEN** the existing load-profile loader and observation guard are applied
  to the generated workbook
- **THEN** the customer columns load as numeric readings on the template's
  timestamp index
- **AND** the observation guard accepts the generated measurements
