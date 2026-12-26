from datetime import datetime

import pandas as pd
import pytest
from openpyxl import Workbook

from forecasting.data import WorkbookFormatError, load_profiles, require_observations


def make_workbook(path, rows):
    workbook = Workbook()
    sheet = workbook.active
    sheet.title = "Load profiles"
    sheet.append(["Customer number", 1, 2])
    sheet.append(["Climate zone", "A", "B"])
    sheet.append(["Unit", "kW", "kW"])
    for row in rows:
        sheet.append(row)
    workbook.save(path)


def test_loads_customer_values_and_preserves_blank_readings(tmp_path):
    path = tmp_path / "profiles.xlsx"
    make_workbook(
        path,
        [
            [datetime(2023, 1, 1, 0, 15), 10, None],
            [datetime(2023, 1, 1, 0, 30), 12, 14],
        ],
    )

    profiles = load_profiles(path)

    assert list(profiles.columns) == ["customer_1", "customer_2"]
    assert profiles.index.name == "timestamp"
    assert profiles.index.tolist() == [
        pd.Timestamp("2023-01-01 00:15"),
        pd.Timestamp("2023-01-01 00:30"),
    ]
    assert profiles["customer_1"].tolist() == [10, 12]
    assert pd.isna(profiles.loc[pd.Timestamp("2023-01-01 00:15"), "customer_2"])
    assert profiles.loc[pd.Timestamp("2023-01-01 00:30"), "customer_2"] == 14


def test_rejects_non_numeric_load_readings(tmp_path):
    path = tmp_path / "profiles.xlsx"
    make_workbook(path, [[datetime(2023, 1, 1, 0, 15), "not-a-reading", 14]])

    with pytest.raises(WorkbookFormatError, match="numeric or blank"):
        load_profiles(path)


def test_preserves_repeated_local_timestamps_in_source_order(tmp_path):
    path = tmp_path / "profiles.xlsx"
    timestamps = [
    datetime(2023, 10, 29, 2, 15),
    datetime(2023, 10, 29, 2, 30),
    datetime(2023, 10, 29, 2, 45),
    datetime(2023, 10, 29, 2, 15),
    datetime(2023, 10, 29, 2, 30),
    datetime(2023, 10, 29, 2, 45),
    ]
    make_workbook(path, [[timestamp, 10, 12] for timestamp in timestamps])

    profiles = load_profiles(path)

    assert profiles.index.tolist() == [pd.Timestamp(timestamp) for timestamp in timestamps]


def test_rejects_unparseable_timestamps(tmp_path):
    path = tmp_path / "profiles.xlsx"
    make_workbook(path, [["not-a-timestamp", 10, 12]])

    with pytest.raises(WorkbookFormatError, match="must have a timestamp"):
        load_profiles(path)


def test_empty_template_cannot_be_used_for_forecasting(tmp_path):
    path = tmp_path / "profiles.xlsx"
    make_workbook(
        path,
        [
            [datetime(2023, 1, 1, 0, 15), None, None],
            [datetime(2023, 1, 1, 0, 30), None, None],
        ],
    )

    with pytest.raises(ValueError, match="No load measurements are populated"):
        require_observations(load_profiles(path))
