"""Analyses of synthetic images for which the right answer is known."""

import math

import numpy as np
import pytest
from samples import culture

from acorn_image.core import (
    AnalysisError,
    CellCountParams,
    Channel,
    ConfluenceParams,
    Correction,
    Image,
    Mode,
    Orientation,
    ParameterError,
    Threshold,
    WoundParams,
    analyze_confluence,
    analyze_wound,
    correct,
    count_cells,
    draw_outline,
    outline_mask,
)


def disks(centres, radius, shape=(200, 200), background=20, brightness=200):
    """Draw bright disks on a dark background."""
    rows, columns = np.indices(shape)
    pixels = np.full(shape, background, dtype=np.uint8)
    for row, column in centres:
        pixels[(rows - row) ** 2 + (columns - column) ** 2 <= radius**2] = brightness
    return Image(pixels)


def scratch(gap, shape=(300, 400)):
    """Draw textured cells with a smooth gap in the given columns."""
    noise = np.random.default_rng(0).integers(60, 200, shape, dtype=np.uint8)
    noise[:, gap] = 128
    return Image(noise)


def count_params(**changes):
    settings = {"seed_threshold": Threshold.OTSU, "min_distance": 5}
    return CellCountParams(**{**settings, **changes})


# Cell counter


def test_counts_separate_cells():
    centres = [(row, column) for row in (40, 100, 160) for column in (30, 80, 130, 170)]

    result = count_cells(disks(centres, radius=10), count_params())

    assert result.cell_count == 12
    assert result.debris_count == 0
    assert result.mean_cell_area_px == pytest.approx(math.pi * 10**2, rel=0.02)
    assert result.sd_cell_area_px == 0


def test_separates_touching_cells():
    image = disks([(100, 80), (100, 98)], radius=10)

    result = count_cells(image, count_params())

    assert result.cell_count == 2


def test_small_objects_are_debris():
    cells = disks([(50, 50), (150, 150)], radius=10).pixels
    specks = disks([(50, 150), (150, 50), (100, 100)], radius=2).pixels

    result = count_cells(Image(np.maximum(cells, specks)), count_params())

    assert (result.cell_count, result.debris_count) == (2, 3)
    assert result.debris[100, 100]
    assert not result.debris[0, 0]
    assert result.cells[100, 100] == 0


def test_specks_much_thinner_than_the_cells_are_ignored():
    cell = disks([(100, 100)], radius=40).pixels
    specks = disks([(20, 20), (20, 180)], radius=2).pixels

    result = count_cells(Image(np.maximum(cell, specks)), count_params())

    assert (result.cell_count, result.debris_count) == (1, 0)


def test_one_line_separates_touching_cells():
    image = disks([(100, 80), (100, 98)], radius=10)
    result = count_cells(image, count_params())

    edges = outline_mask(result.regions)[100, 82:97]

    assert np.count_nonzero(np.diff(edges.astype(int)) == 1) == 1


def test_counts_dark_cells_when_inverted():
    bright = disks([(50, 50), (150, 150)], radius=10)
    dark = Image(255 - bright.pixels)

    result = count_cells(dark, count_params(correction=Correction(invert=True)))

    assert result.cell_count == 2


def test_no_cells_has_undefined_mean_area():
    result = count_cells(
        disks([(50, 50)], radius=10), count_params(min_cell_area=10_000)
    )

    assert (result.cell_count, result.debris_count) == (0, 1)
    assert math.isnan(result.mean_cell_area_px)
    assert result.covered_area_pct == 0


def test_blank_image_has_no_cells():
    blank = Image(np.full((50, 50), 7, dtype=np.uint8))

    result = count_cells(blank, count_params())

    assert (result.cell_count, result.debris_count) == (0, 0)


def test_zero_offset_is_not_replaced_by_an_earlier_one():
    image = disks([(50, 50)], radius=10)

    shifted = count_cells(image, count_params(outline_offset_pct=-30))
    plain = count_cells(image, count_params(outline_offset_pct=0))

    assert shifted.covered_area_pct > 90
    assert plain.covered_area_pct < 5


def test_cell_area_in_micrometres():
    result = count_cells(disks([(50, 50)], radius=10), count_params(pixel_size_um=0.5))

    assert result.mean_cell_area_um2 == pytest.approx(result.mean_cell_area_px / 4)
    assert "mean_cell_area_um2" in result.measurements()


def test_minimum_threshold_explains_why_it_failed():
    ramp = Image(np.tile(np.arange(256, dtype=np.uint8), (50, 1)))

    with pytest.raises(AnalysisError, match="Choose Otsu or Mean"):
        count_cells(ramp, count_params(seed_threshold=Threshold.MINIMUM))


# Wound healing and confluence


def plain_params(params_type, **changes):
    settings = {"correction": Correction(), "smoothing_radius": 3}
    return params_type(**{**settings, **changes})


def test_wound_of_known_width():
    result = analyze_wound(scratch(slice(150, 250)), plain_params(WoundParams))

    assert result.width_px == pytest.approx(100, abs=4)
    assert result.area_pct == pytest.approx(25, abs=1)
    assert "wound_width_um" not in result.measurements()


def test_horizontal_wound_is_measured_along_the_image_width():
    vertical = scratch(slice(150, 250))
    horizontal = Image(vertical.pixels.T.copy())

    result = analyze_wound(
        horizontal, plain_params(WoundParams, orientation=Orientation.HORIZONTAL)
    )

    assert result.width_px == pytest.approx(100, abs=4)


def test_wound_in_micrometres():
    result = analyze_wound(
        scratch(slice(150, 250)), plain_params(WoundParams, pixel_size_um=2.0)
    )

    assert result.width_um == pytest.approx(2 * result.width_px)
    assert result.area_um2 == pytest.approx(4 * result.free.sum())


def test_confluence_of_a_sparse_culture():
    image, covered_pct = culture(cells=25)

    result = analyze_confluence(image, ConfluenceParams())

    assert result.confluence_pct == pytest.approx(covered_pct, abs=3)


@pytest.mark.parametrize("cells", [0, 3])
def test_a_higher_offset_handles_nearly_empty_images(cells):
    image, covered_pct = culture(cells)

    result = analyze_confluence(image, ConfluenceParams(offset_pct=1))

    assert result.confluence_pct == pytest.approx(covered_pct, abs=0.5)
    assert not result.needs_check


@pytest.mark.parametrize("cells", [0, 3])
@pytest.mark.parametrize("equalize", [False, True])
def test_nearly_empty_images_need_a_check(cells, equalize):
    image, _ = culture(cells)
    params = ConfluenceParams(correction=Correction(equalize=equalize))

    result = analyze_confluence(image, params)

    assert result.confluence_pct > 90
    assert result.measurements()["needs_check"]


@pytest.mark.parametrize("cells", [25, 200])
def test_other_images_do_not_need_a_check(cells):
    image, _ = culture(cells)

    assert not analyze_confluence(image, ConfluenceParams()).needs_check


def test_check_copes_with_a_missing_threshold():
    image, _ = culture(cells=200)
    params = ConfluenceParams(
        correction=Correction(equalize=True), threshold=Threshold.MINIMUM
    )

    assert analyze_confluence(image, params).confluence_pct > 0


def test_dark_stained_cells():
    pixels = np.full((200, 200), 220, dtype=np.uint8)
    pixels[:, :50] = 40

    result = analyze_confluence(
        Image(pixels),
        plain_params(ConfluenceParams, mode=Mode.CONTRAST, threshold=Threshold.OTSU),
    )

    assert result.confluence_pct == pytest.approx(25, abs=0.5)


@pytest.mark.parametrize(("position", "row"), [(0, 0), (50, 150), (100, 299)])
def test_signal_row_covers_the_whole_height(position, row):
    result = analyze_wound(scratch(slice(150, 250)), plain_params(WoundParams))

    np.testing.assert_array_equal(result.signal_row(position), result.signal[row])


# Correction and drawing


def test_gray_channel_of_a_colour_image_is_not_the_red_one():
    pixels = np.zeros((4, 4, 3), dtype=np.uint8)
    pixels[..., 1] = 200

    assert correct(Image(pixels), Correction(channel=Channel.GRAY)).min() > 100
    assert correct(Image(pixels), Correction(channel=Channel.RED)).max() == 0
    assert correct(Image(pixels), Correction(channel=Channel.GREEN)).min() == 200


def test_gray_image_ignores_the_channel():
    image = disks([(50, 50)], radius=10)

    corrected = correct(image, Correction(channel=Channel.BLUE))

    np.testing.assert_array_equal(corrected, image.pixels)


def test_outline_leaves_the_image_unchanged():
    image = disks([(50, 50)], radius=10)
    before = image.pixels.copy()
    result = count_cells(image, count_params())

    outlined = draw_outline(image, result.regions, width=3, color=(0, 0, 255))

    np.testing.assert_array_equal(image.pixels, before)
    assert tuple(outlined[50, 60]) == (0, 0, 255)
    assert tuple(outlined[50, 50]) == (200, 200, 200)


@pytest.mark.parametrize(
    ("params_type", "setting"),
    [
        (Correction, {"brightness": 0}),
        (Correction, {"contrast": -1}),
        (Correction, {"blur_radius": -1}),
        (WoundParams, {"smoothing_radius": -1}),
        (WoundParams, {"min_free_area_pct": 101}),
        (WoundParams, {"offset_pct": 150}),
        (WoundParams, {"pixel_size_um": 0}),
        (ConfluenceParams, {"min_cell_area_pct": -1}),
        (CellCountParams, {"min_distance": 0}),
        (CellCountParams, {"separation_radius": 0}),
        (CellCountParams, {"min_cell_area": -1}),
        (CellCountParams, {"seed_offset_pct": -101}),
        (CellCountParams, {"pixel_size_um": -2}),
    ],
)
def test_settings_out_of_range_are_rejected(params_type, setting):
    with pytest.raises(ParameterError):
        params_type(**setting)
