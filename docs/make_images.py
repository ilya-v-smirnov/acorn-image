"""Create the pictures used in the documentation.

Run ``python docs/make_images.py`` from the project folder after changing how the
program looks. Nothing appears on the screen.
"""

import sys
import tempfile
from collections.abc import Sequence
from pathlib import Path

import numpy as np
from PIL import Image as PILImage
from PySide6.QtCore import QSettings, Qt
from PySide6.QtWidgets import QApplication

from acorn_image.core import (
    CellCountParams,
    Correction,
    Threshold,
    WoundParams,
    analyze_wound,
    count_cells,
    draw_outline,
    load_image,
)
from acorn_image.gui.app import set_up
from acorn_image.gui.main_window import MainWindow

ROOT = Path(__file__).resolve().parent.parent
TARGET = ROOT / "docs" / "images"
SAMPLES = ROOT / "Sample Images"
WIDTH = 1600
CELLS = CellCountParams(
    correction=Correction(invert=True),
    seed_threshold=Threshold.OTSU,
    outline_offset_pct=-14,
    min_distance=8,
    separation_radius=15,
    min_cell_area=200,
)

sys.path.insert(0, str(ROOT / "tests"))
from samples import restored_cells  # noqa: E402


def save(image: PILImage.Image, name: str) -> None:
    """Save a picture at the width used in the documentation."""
    image = image.convert("RGB")
    if image.width > WIDTH:
        height = round(image.height * WIDTH / image.width)
        image = image.resize((WIDTH, height), PILImage.Resampling.LANCZOS)
    image.save(TARGET / f"{name}.jpg", quality=88, optimize=True)


def save_steps(panels: Sequence[np.ndarray], name: str) -> None:
    """Save pictures of equal size next to each other."""
    images = [PILImage.fromarray(panel).convert("RGB") for panel in panels]
    width, height = images[0].size
    gap = width // 40
    strip = PILImage.new(
        "RGB", (len(images) * (width + gap) - gap, height), (255, 255, 255)
    )
    for index, image in enumerate(images):
        strip.paste(image, (index * (width + gap), 0))
    save(strip, name)


def wound_steps() -> None:
    """Show how the wound is found."""
    image = load_image(SAMPLES / "Wounds" / "01.JPG")
    result = analyze_wound(image, WoundParams())
    texture = np.clip(result.signal / (4 * result.threshold), 0, 1) * 255
    save_steps(
        [
            image.pixels,
            result.corrected,
            texture.astype(np.uint8),
            np.where(result.signal > result.threshold, 255, 0).astype(np.uint8),
            draw_outline(image, result.regions, width=7),
        ],
        "steps_wound",
    )


def cell_steps(folder: Path) -> None:
    """Show how cells are counted, on a small part of the image."""
    image = load_image(folder / "04.png")
    result = count_cells(image, CELLS)
    part = np.s_[180:480, 680:1080]
    colors = np.random.default_rng(3).integers(70, 256, (result.cells.max() + 1, 3))
    colors[0] = 0
    panels = [
        image.pixels,
        result.corrected,
        colors[result.cells].astype(np.uint8),
        draw_outline(image, result.regions, width=2),
    ]
    save_steps(
        [panel[part].repeat(2, axis=0).repeat(2, axis=1) for panel in panels],
        "steps_cells",
    )


def window_pictures(app: QApplication, folder: Path) -> None:
    """Show the main window with each assay."""
    settings = QSettings(str(folder / "settings.ini"), QSettings.Format.IniFormat)
    window = MainWindow(settings)
    window.setAttribute(Qt.WidgetAttribute.WA_DontShowOnScreen)
    window.show()

    def wait() -> None:
        while window.busy:
            app.processEvents()
        for _ in range(5):
            app.processEvents()

    def picture(name: str) -> None:
        wait()
        path = folder / f"{name}.png"
        window.grab().save(str(path))
        with PILImage.open(path) as image:
            save(image, name)

    window.open_folder(SAMPLES / "Wounds")
    window.analyse_all()
    wait()
    window.files.list.setCurrentRow(1)
    wait()
    window.view.profile.setChecked(True)
    picture("window_wound")

    window.choose_assay(1)
    window.open_folder(SAMPLES / "Confluent")
    window.view.profile.setChecked(False)
    window.analyse_all()
    picture("window_confluence")

    window.choose_assay(2)
    window.open_folder(folder / "Cells")
    window.files.list.setCurrentRow(1)
    window.session.form.set_params(CELLS)
    window.view.outline_width.setValue(2)
    window.analyse()
    wait()
    window.add_to_report()
    picture("window_cells")


def main() -> None:
    """Create every picture."""
    TARGET.mkdir(exist_ok=True)
    app = QApplication([])
    set_up(app)
    app.styleHints().setColorScheme(Qt.ColorScheme.Light)
    with tempfile.TemporaryDirectory() as name:
        cells = Path(name) / "Cells"
        cells.mkdir()
        for number in ("03", "04"):
            restored_cells(number).save(cells / f"{number}.png")
        wound_steps()
        cell_steps(cells)
        window_pictures(app, Path(name))


if __name__ == "__main__":
    main()
