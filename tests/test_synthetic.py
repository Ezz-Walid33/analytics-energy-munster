import hashlib
import json
import math
from datetime import datetime

import pandas as pd
import pytest
from openpyxl import Workbook, load_workbook

from forecasting.data import load_profiles, require_observations
from forecasting.synthetic import (
    GENERATOR_VERSION,
    SYNTHETIC_NOTICE,
    SyntheticDataError,
    SyntheticSeries,
    diurnal_factor,
    generate_synthetic_workbook,
    main,
    read_template_structure,
    seasonal_factor,
    weekday_factor,
)


def make_template(path, timestamps, *, sentinel=False):
    zones = ("A", "B")
    workbook = Workbook()
    load_sheet = workbook.active
    load_sheet.title = "Load profiles"
    load_sheet.append(["Customer number", 1, 2, None])
    load_sheet.append(["Climate zone", *zones, "Die Klimazonen umfassen ..."])
    load_sheet.append(["Unit", "kW", "kW", None])
    for timestamp in timestamps:
        load_sheet.append(
            [timestamp, 12345.678 if sentinel else None, 12345.678 if sentinel else None, None]
        )

    climate_sheet = workbook.create_sheet("Climate zone")
    climate_sheet.append(["Climate zone", "A", "A", "A", None, "B", "B", "B"])
    climate_sheet.append(
        [
            "Merkmal",
            "Wetterdaten (Globalstrahlung IST)",
            "Wetterdaten (Temperatur IST)",
            "Wetterdaten (Wind IST)",
            None,
            "Wetterdaten (Globalstrahlung IST)",
            "Wetterdaten (Temperatur IST)",
            "Wetterdaten (Wind IST)",
        ]
    )
    climate_sheet.append(
        [
            None,
            "global radiation - actual",
            "temperature - actual",
            "wind - actual",
            None,
            "global radiation - actual",
            "temperature - actual",
            "wind - actual",
        ]
    )
    climate_sheet.append(["Unit", "W/m²", "°C", "m/s", None, "W/m²", "°C", "m/s"])
    for timestamp in timestamps:
        climate_sheet.append(
            [timestamp, *([-999.0 if sentinel else None] * 7)]
        )

    explanations = workbook.create_sheet("Explanations of the columns")
    explanations.append(["Globalstrahlung IST", "Strahlungsfluss in Watt pro Quadratmeter"])
    explanations.append(["Temperatur IST", "Gemessene Temperatur in Grad Celsius"])
    explanations.append(["Wind IST", "Windgeschwindigkeit in Meter pro Sekunde"])
    workbook.save(path)
    return path


def short_timestamps():
    return [
        datetime(2023, 7, 1, 11, 45),
        datetime(2023, 7, 1, 12, 0),
        datetime(2023, 10, 29, 2, 45),
        datetime(2023, 10, 29, 2, 45),
        datetime(2023, 10, 29, 3, 0),
        datetime(2024, 1, 15, 2, 0),
    ]


def file_hash(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def test_reads_structure_without_reading_measurement_cells(tmp_path):
    timestamps = short_timestamps()
    blank = make_template(tmp_path / "blank.xlsx", timestamps)
    sentinel = make_template(tmp_path / "sentinel.xlsx", timestamps, sentinel=True)
    before = file_hash(sentinel)

    structure = read_template_structure(sentinel)
    blank_structure = read_template_structure(blank)

    assert file_hash(sentinel) == before
    assert structure.load_timestamps == tuple(timestamps)
    assert structure.climate_timestamps == tuple(timestamps)
    assert structure.load_value_columns == (1, 2)
    assert len(structure.climate_value_columns) == 6
    assert structure.spacer_columns == (4,)
    assert structure.load_metadata[0][:3] == ("Customer number", 1, 2)
    assert structure.climate_metadata[3][1] == "W/m²"
    assert structure == blank_structure


def test_rejects_unexpected_template_layout(tmp_path):
    path = make_template(tmp_path / "bad.xlsx", short_timestamps())
    workbook = load_workbook(path)
    workbook["Load profiles"]["A1"] = "Wrong header"
    workbook.save(path)

    with pytest.raises(SyntheticDataError, match="metadata rows"):
        read_template_structure(path)

    workbook = load_workbook(path)
    del workbook["Climate zone"]
    workbook.save(path)
    with pytest.raises(SyntheticDataError, match="must contain"):
        read_template_structure(path)


def test_factors_match_hand_calculated_values():
    assert diurnal_factor(18.0, 18.0) == pytest.approx(1.0)
    assert diurnal_factor(6.0, 18.0) == pytest.approx(0.35)
    assert diurnal_factor(12.0, 18.0) == pytest.approx(0.675)
    assert weekday_factor(0) == 1.0
    assert weekday_factor(4) == 1.0
    assert weekday_factor(5) == 0.82
    assert weekday_factor(6) == 0.82
    assert seasonal_factor(15) == pytest.approx(1.12)
    assert seasonal_factor(15 + 365 / 4) == pytest.approx(1.0)
    assert seasonal_factor(15 + 365 / 2) == pytest.approx(0.88)
    with pytest.raises(ValueError, match="weekday"):
        weekday_factor(7)


def test_seeded_values_are_reproducible_and_seed_sensitive(tmp_path):
    structure = read_template_structure(make_template(tmp_path / "base.xlsx", short_timestamps()))
    first = list(SyntheticSeries(structure, 42).rows())
    second = list(SyntheticSeries(structure, 42).rows())
    different = list(SyntheticSeries(structure, 43).rows())

    assert first == second
    assert first != different


def test_values_respect_units_and_physical_bounds(tmp_path):
    timestamps = [
        datetime(2023, 7, 1, 12, 0),
        datetime(2023, 7, 1, 2, 0),
        datetime(2024, 1, 15, 12, 0),
        datetime(2024, 1, 15, 2, 0),
    ]
    structure = read_template_structure(make_template(tmp_path / "base.xlsx", timestamps))
    rows = list(SyntheticSeries(structure, 20260101).rows())

    noon_loads = [row[1] for row in rows if row[0].hour == 12]
    night_loads = [row[1] for row in rows if row[0].hour == 2]
    assert all(math.isfinite(v) and v >= 0 for _, loads, _ in rows for v in loads)
    assert sum(sum(row) for row in noon_loads) > sum(sum(row) for row in night_loads)

    for timestamp, _, weather in rows:
        assert len(weather) == 8
        assert weather[4] is None
        values = [v for v in weather if v is not None]
        assert all(math.isfinite(v) for v in values)
        for index, kind, _ in structure.climate_value_columns:
            value = weather[index]
            if kind == "radiation":
                assert value >= 0
                if not 6 <= timestamp.hour < 18:
                    assert value == 0.0
            elif kind == "temperature":
                assert -15 <= value <= 35
            elif kind == "wind":
                assert 0 <= value <= 15

    assert rows[0][2][1] > 0


def generate_fixture(tmp_path, *, seed=20260101, sentinel=False):
    tmp_path.mkdir(parents=True, exist_ok=True)
    root = tmp_path / "synthetic"
    template = make_template(
        tmp_path / "template.xlsx", short_timestamps(), sentinel=sentinel
    )
    output = root / "load_profiles_synthetic.xlsx"
    generate_synthetic_workbook(template, output, seed, synthetic_root=root)
    return template, output


def sheet_rows(path, sheet_name):
    workbook = load_workbook(path, read_only=True, data_only=True)
    try:
        return [tuple(row) for row in workbook[sheet_name].iter_rows(values_only=True)]
    finally:
        workbook.close()


def trim_trailing(row):
    return row[: max((i + 1 for i, value in enumerate(row) if value is not None), default=0)]


def value_at(row, index):
    return row[index] if index < len(row) else None


def test_generated_workbook_mirrors_template_structure(tmp_path):
    template, output = generate_fixture(tmp_path)
    template_rows = sheet_rows(template, "Load profiles")
    output_rows = sheet_rows(output, "Load profiles")
    assert [row[0] for row in output_rows] == [row[0] for row in template_rows]
    assert [trim_trailing(row) for row in output_rows[:3]] == [
        trim_trailing(row) for row in template_rows[:3]
    ]
    assert all(value_at(row, 3) is None for row in output_rows[3:])
    assert all(all(isinstance(v, (int, float)) for v in row[1:3]) for row in output_rows[3:])

    climate_template = sheet_rows(template, "Climate zone")
    climate_output = sheet_rows(output, "Climate zone")
    assert [row[0] for row in climate_output] == [row[0] for row in climate_template]
    assert [trim_trailing(row) for row in climate_output[:4]] == [
        trim_trailing(row) for row in climate_template[:4]
    ]
    assert all(value_at(row, 4) is None for row in climate_output[4:])
    assert all(
        all(
            isinstance(value_at(row, i), (int, float))
            for i in range(1, len(climate_template[0]))
            if i != 4
        )
        for row in climate_output[4:]
    )

    explanations = sheet_rows(output, "Explanations of the columns")
    assert [trim_trailing(row) for row in explanations[:3]] == [
        trim_trailing(row) for row in sheet_rows(template, "Explanations of the columns")
    ]
    assert SYNTHETIC_NOTICE in explanations[-1]


def test_template_measurement_cells_do_not_affect_output(tmp_path):
    blank = make_template(
        tmp_path / "blank.xlsx",
        short_timestamps(),
        sentinel=False
    )

    sentinel = make_template(
        tmp_path / "sentinel.xlsx",
        short_timestamps(),
        sentinel=True
    )

    blank_before = file_hash(blank)
    sentinel_before = file_hash(sentinel)

    root = tmp_path / "synthetic"

    blank_out = root / "blank_synthetic.xlsx"
    sentinel_out = root / "sentinel_synthetic.xlsx"

    generate_synthetic_workbook(
        blank, blank_out, synthetic_root=root
    )

    generate_synthetic_workbook(
        sentinel, sentinel_out, synthetic_root=root
    )

    assert sheet_rows(blank_out, "Load profiles") == \
        sheet_rows(sentinel_out, "Load profiles")

    assert sheet_rows(blank_out, "Climate zone") == \
        sheet_rows(sentinel_out, "Climate zone")

    assert file_hash(blank) == blank_before
    assert file_hash(sentinel) == sentinel_before

def test_manifest_labels_synthetic_provenance(tmp_path):
    _, output = generate_fixture(tmp_path, seed=1234)
    manifest = json.loads(output.with_name(f"{output.stem}.manifest.json").read_text(encoding="utf-8"))

    assert manifest["synthetic"] is True
    assert manifest["seed"] == 1234
    assert manifest["generator_version"] == GENERATOR_VERSION
    assert manifest["template_structure"]["intervals"] == len(short_timestamps())
    assert manifest["template_structure"]["sheet_names"] == [
        "Load profiles",
        "Climate zone",
        "Explanations of the columns",
    ]


def test_refuses_output_outside_synthetic_directory(tmp_path):
    root = tmp_path / "synthetic"
    template = make_template(tmp_path / "template.xlsx", short_timestamps())
    outside = tmp_path / "outside" / "load_profiles_synthetic.xlsx"
    with pytest.raises(SyntheticDataError, match="inside the synthetic directory"):
        generate_synthetic_workbook(template, outside, synthetic_root=root)
    assert not outside.exists()

    misnamed = root / "template.xlsx"
    with pytest.raises(SyntheticDataError, match="contain 'synthetic'"):
        generate_synthetic_workbook(template, misnamed, synthetic_root=root)
    assert not misnamed.exists()


def test_cli_writes_synthetic_output_with_seed(tmp_path, monkeypatch, capsys):
    monkeypatch.chdir(tmp_path)
    template = make_template(tmp_path / "template.xlsx", short_timestamps())
    main(["--template", str(template), "--seed", "7"])

    output = tmp_path / "data" / "synthetic" / "load_profiles_synthetic.xlsx"
    assert output.exists()
    manifest = json.loads(output.with_name(f"{output.stem}.manifest.json").read_text(encoding="utf-8"))
    assert manifest["seed"] == 7
    assert "fabricated" in capsys.readouterr().out


def test_existing_loader_accepts_synthetic_workbook(tmp_path):
    _, output = generate_fixture(tmp_path)
    profiles = load_profiles(output)
    require_observations(profiles)

    assert list(profiles.columns) == ["customer_1", "customer_2"]
    assert profiles.index.tolist() == [
        pd.Timestamp(timestamp) for timestamp in short_timestamps()
    ]
    assert profiles.notna().to_numpy().all()
    assert (profiles.to_numpy() >= 0).all()
