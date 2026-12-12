"""Running analyses without blocking the window."""

from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from PySide6.QtCore import QObject, QThread, Signal

from acorn_image.core import (
    BatchItem,
    Image,
    draw_outline,
    run_batch,
    save_image,
    unused_path,
)
from acorn_image.gui.assays import AnyResult, Assay


@dataclass(frozen=True)
class Outline:
    """How to draw the outline, and the folder for outlined images if wanted."""

    width: int
    color: tuple[int, int, int]
    folder: Path | None = None

    def save(self, assay: Assay, path: Path, image: Image, result: AnyResult) -> None:
        """Save the outlined image if there is a folder for it."""
        if self.folder is not None:
            pixels = draw_outline(image, result.regions, self.width, self.color)
            name = f"{path.stem}_{assay.suffix}"
            save_image(pixels, unused_path(self.folder, name, ".png"))


@dataclass(frozen=True, eq=False)
class Outcome:
    """An analysed image.

    Attributes:
        item: The result or the error.
        params: The settings used.
        save_error: Why the outlined image could not be saved, if it could not.
    """

    item: BatchItem[AnyResult]
    params: Any
    save_error: str | None = None


class AnalysisThread(QThread):
    """Analyses images one by one until done or interrupted."""

    ready = Signal(object)
    """An image is done. Carries an ``Outcome``."""

    def __init__(
        self,
        parent: QObject,
        assay: Assay,
        paths: Sequence[Path],
        params: Any,
        outline: Outline,
    ) -> None:
        """Prepare the analysis. Call ``start`` to begin."""
        super().__init__(parent)
        self._assay = assay
        self._paths = list(paths)
        self._params = params
        self._outline = outline

    def run(self) -> None:
        """Analyse the images."""
        for item in run_batch(self._paths, self._assay.analyze, self._params):
            save_error = None
            if item.result is not None and item.image is not None:
                try:
                    self._outline.save(self._assay, item.path, item.image, item.result)
                except OSError as error:
                    save_error = str(error)
            self.ready.emit(Outcome(item, self._params, save_error))
            if self.isInterruptionRequested():
                return
