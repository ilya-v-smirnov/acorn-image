"""Reading images, batches, reports and file names."""

import csv
from pathlib import Path

import numpy as np
import pytest
from PIL import Image as PILImage

from acorn_image.core import (
    ConfluenceParams,
    CsvStyle,
    Image,
    ImageLoadError,
    Report,
    WoundParams,
    analyze_confluence,
    find_images,
    load_image,
    run_batch,
    save_image,
    unused_path,
)

GRAY = np.arange(64, dtype=np.uint8).reshape(8, 8)


def save(path, pixels=GRAY):
    PILImage.fromarray(pixels).save(path)
    return path


# Reading images


@pytest.mark.parametrize("extension", ["png", "tif", "bmp"])
def test_gray_formats_load_exactly(tmp_path, extension):
    image = load_image(save(tmp_path / f"image.{extension}"))

    assert image.is_gray
    np.testing.assert_array_equal(image.pixels, GRAY)


def test_transparency_is_discarded(tmp_path):
    pixels = np.full((4, 5, 4), 100, dtype=np.uint8)

    image = load_image(save(tmp_path / "image.png", pixels))

    assert image.pixels.shape == (4, 5, 3)
    assert (image.height, image.width) == (4, 5)


def test_sixteen_bit_image_is_stretched_to_eight_bits(tmp_path):
    pixels = np.array([[1000, 2000], [3000, 5000]], dtype=np.uint16)

    image = load_image(save(tmp_path / "image.tif", pixels))

    np.testing.assert_array_equal(image.pixels, [[0, 64], [128, 255]])


def test_uniform_sixteen_bit_image_is_black(tmp_path):
    pixels = np.full((3, 3), 900, dtype=np.uint16)

    assert load_image(save(tmp_path / "image.tif", pixels)).pixels.max() == 0


def test_multi_frame_image_is_rejected(tmp_path):
    frame = PILImage.fromarray(GRAY)
    frame.save(tmp_path / "stack.tif", save_all=True, append_images=[frame, frame])

    with pytest.raises(ImageLoadError, match="3 frames"):
        load_image(tmp_path / "stack.tif")


def test_damaged_and_missing_files_are_named_in_the_error(tmp_path):
    (tmp_path / "broken.jpg").write_text("not an image")

    for name in ("broken.jpg", "missing.jpg"):
        with pytest.raises(ImageLoadError, match=name):
            load_image(tmp_path / name)


def test_image_rejects_other_data():
    with pytest.raises(ImageLoadError):
        Image(np.zeros((3, 3)))  # type: ignore[arg-type]


# Files


def test_find_images(tmp_path):
    nested = tmp_path / "nested"
    nested.mkdir()
    save(tmp_path / "b.PNG")
    save(tmp_path / "a.tif")
    save(nested / "c.jpg")
    (tmp_path / "notes.txt").write_text("text")

    assert [path.name for path in find_images(tmp_path)] == ["a.tif", "b.PNG"]
    assert nested / "c.jpg" in find_images(tmp_path, recursive=True)


def test_saved_images_never_overwrite_each_other(tmp_path):
    for _ in range(2):
        save_image(GRAY, unused_path(tmp_path, "scratch_wound", ".jpg"))

    names = [path.name for path in find_images(tmp_path)]
    assert names == ["scratch_wound_000.jpg", "scratch_wound_001.jpg"]


# Batches


def test_batch_continues_after_a_damaged_file(tmp_path):
    (tmp_path / "1.png").write_text("not an image")
    save(tmp_path / "2.png")

    items = list(
        run_batch(find_images(tmp_path), analyze_confluence, ConfluenceParams())
    )

    assert items[0].result is None
    assert "1.png" in (items[0].error or "")
    assert items[1].error is None
    assert items[1].result is not None


def test_batch_survives_an_unexpected_error(tmp_path):
    def fail(image, params):
        raise ZeroDivisionError("oops")

    (item,) = run_batch([save(tmp_path / "1.png")], fail, None)

    assert item.error == "Unexpected ZeroDivisionError: oops"


def test_batch_works_on_demand(tmp_path):
    seen = []
    paths = [save(tmp_path / f"{number}.png") for number in range(3)]

    batch = run_batch(paths, lambda image, params: seen.append(image.path), None)
    next(batch)

    assert seen == paths[:1]


# Reports


def test_same_result_is_added_once():
    report = Report()

    assert report.add(Path("1.jpg"), WoundParams(), {"area": 1.5})
    assert report.add(Path("2.jpg"), WoundParams(), {"area": 1.5})
    assert not report.add(Path("1.jpg"), WoundParams(), {"area": 1.5})
    assert report.add(Path("1.jpg"), WoundParams(offset_pct=1), {"area": 1.5})
    assert len(report) == 3


def test_undefined_values_do_not_defeat_the_duplicate_check():
    report = Report()

    assert report.add(Path("1.jpg"), WoundParams(), {"mean": float("nan")})
    assert not report.add(Path("1.jpg"), WoundParams(), {"mean": float("nan")})


@pytest.mark.parametrize(
    ("style", "delimiter", "number"),
    [(CsvStyle.INTERNATIONAL, ",", "24.52"), (CsvStyle.EUROPEAN, ";", "24,52")],
)
def test_saving_does_not_change_the_report(tmp_path, style, delimiter, number):
    report = Report()
    report.add(Path("папка.v2/снимок.jpg"), WoundParams(), {"area": 24.52})
    report.add(Path("2.jpg"), WoundParams(), {"area": float("nan"), "extra": 3})
    before = report.rows

    report.save_csv(tmp_path / "report.csv", style)

    assert str(report.rows) == str(before)
    assert not report.add(Path("папка.v2/снимок.jpg"), WoundParams(), {"area": 24.52})
    with (tmp_path / "report.csv").open(newline="", encoding="utf-8-sig") as file:
        first, second = csv.DictReader(file, delimiter=delimiter)
    assert first["file"] == str(Path("папка.v2/снимок.jpg"))
    assert (first["area"], first["extra"]) == (number, "")
    assert (second["area"], second["extra"]) == ("", "3")
    assert first["threshold"] == "Mean"
    assert first["equalize"] == "True"


def test_rows_are_copies():
    report = Report()
    report.add(Path("1.jpg"), WoundParams(), {"area": 1.0})

    report.rows[0]["area"] = 99

    assert report.rows[0]["area"] == 1.0
    report.clear()
    assert report.columns == []
