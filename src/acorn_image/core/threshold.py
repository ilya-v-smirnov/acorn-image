"""Turning a corrected image into a black and white one."""

from collections.abc import Callable
from enum import StrEnum

import numpy as np
from numpy.typing import NDArray
from skimage.filters import sobel, threshold_mean, threshold_minimum, threshold_otsu

from acorn_image.core.errors import AnalysisError


class Threshold(StrEnum):
    """How the threshold is chosen from the pixel values."""

    MEAN = "Mean"
    OTSU = "Otsu"
    MINIMUM = "Minimum"


class Mode(StrEnum):
    """What distinguishes cells from the background."""

    BORDERS = "Borders"
    """Cells have visible texture. Suits unstained cells."""

    CONTRAST = "Contrast"
    """Cells are darker than the background. Suits stained cells."""


_FUNCTIONS: dict[Threshold, Callable[[NDArray[np.generic]], float]] = {
    Threshold.MEAN: threshold_mean,
    Threshold.OTSU: threshold_otsu,
    Threshold.MINIMUM: threshold_minimum,
}


def find_threshold(
    values: NDArray[np.generic], method: Threshold, offset_pct: float = 0.0
) -> float:
    """Choose a threshold and shift it by a percentage of the value range.

    The range is 256 for 8-bit images and 1 for images of fractions.

    Raises:
        AnalysisError: ``Minimum`` was chosen and the histogram lacks two peaks.
    """
    try:
        threshold = float(_FUNCTIONS[method](values))
    except RuntimeError as error:
        raise AnalysisError(
            "The Minimum threshold needs an image whose histogram has two distinct "
            "peaks. Choose Otsu or Mean for this image."
        ) from error
    if values.dtype == np.uint8:
        return threshold + round(offset_pct * 256 / 100)
    return threshold + offset_pct / 100


def texture(corrected: NDArray[np.uint8]) -> NDArray[np.float64]:
    """Return the edge strength of every pixel, between 0 and 1."""
    strength: NDArray[np.float64] = sobel(corrected)
    return strength
