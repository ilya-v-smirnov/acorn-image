"""The rewritten core must reproduce the numbers of the original program.

``data/legacy_baseline.json`` was recorded with the original analysis code of 2019
(revision bfe6776), changed only as needed to run on current libraries. This
includes ``threshold_rel=0.1`` for ``corner_peaks``, its default value in 2019.
"""

import csv
import json
from pathlib import Path

import pytest
from samples import CELLS, SAMPLES, WOUND_REPORT_SETTINGS, restored_cells

from acorn_image.core import (
    CellCountParams,
    Channel,
    ConfluenceParams,
    Correction,
    Threshold,
    WoundParams,
    analyze_confluence,
    analyze_wound,
    count_cells,
    load_image,
)

BASELINE = json.loads(
    (Path(__file__).parent / "data" / "legacy_baseline.json").read_text("utf-8")
)
WOUND = WoundParams(
    smoothing_radius=WOUND_REPORT_SETTINGS["disk_radius"],
    min_free_area_pct=WOUND_REPORT_SETTINGS["min_wound"],
    min_cell_area_pct=WOUND_REPORT_SETTINGS["min_objects"],
)
CELL_PARAMS = {
    "03": CellCountParams(),
    "04": CellCountParams(
        correction=Correction(channel=Channel.GRAY, invert=True),
        seed_threshold=Threshold.OTSU,
        outline_offset_pct=-14,
        min_distance=8,
        separation_radius=15,
        min_cell_area=200,
    ),
}


def wound_report_of_2019():
    path = SAMPLES / "Wounds" / "Results" / "report.csv"
    with path.open(newline="", encoding="utf-8") as file:
        return {
            row["file"].replace("\\", "/").rsplit("/", 1)[-1]: row
            for row in csv.DictReader(file, delimiter=";")
        }


@pytest.mark.parametrize("name", BASELINE["wound"])
def test_wound(name):
    result = analyze_wound(load_image(SAMPLES / "Wounds" / name), WOUND)

    expected = BASELINE["wound"][name]
    assert result.area_pct == pytest.approx(expected["area_pct"], abs=0.005)
    assert result.width_px == pytest.approx(expected["width_px"], abs=0.05)
    # Libraries have changed since 2019, hence the wider tolerance.
    reported = wound_report_of_2019()[name]
    assert result.area_pct == pytest.approx(float(reported["wound_area"]), abs=0.1)
    assert result.width_px == pytest.approx(float(reported["wound_width"]), abs=1.5)


# The original program evened out local contrast by default.
CONFLUENCE = ConfluenceParams(
    correction=Correction(contrast=1.2, blur_radius=1, equalize=True)
)


@pytest.mark.parametrize("name", BASELINE["confluence"])
def test_confluence(name):
    image = load_image(SAMPLES / "Confluent" / name)

    result = analyze_confluence(image, CONFLUENCE)

    expected = BASELINE["confluence"][name]["confluence_pct"]
    assert result.confluence_pct == pytest.approx(expected, abs=0.005)


@pytest.mark.parametrize("name", BASELINE["confluence"])
def test_confluence_of_the_samples_needs_no_check(name):
    image = load_image(SAMPLES / "Confluent" / name)

    assert not analyze_confluence(image, ConfluenceParams()).needs_check


@pytest.mark.parametrize("name", CELLS)
def test_cell_count(name, tmp_path):
    path = tmp_path / "cells.png"
    restored_cells(name).save(path)

    result = count_cells(load_image(path), CELL_PARAMS[name])

    expected = BASELINE["cells"][name]
    assert result.cell_count == expected["cells"]
    assert result.debris_count == expected["debris"]
    for key in ("mean_cell_area_px", "sd_cell_area_px", "covered_area_pct"):
        assert getattr(result, key) == pytest.approx(expected[key], rel=1e-6)
    # The photograph is only an approximation, see ``restored_cells``.
    assert result.cell_count == pytest.approx(CELLS[name]["reported_cells"], rel=0.05)
    objects = result.cell_count + result.debris_count
    assert objects == pytest.approx(CELLS[name]["reported_objects"], rel=0.05)
