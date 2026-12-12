"""Cell-free area: the wound healing and confluence assays.

Both assays split the image into cells and free space in the same way. The wound
assay reports the free space, the confluence assay reports the rest.
"""

from dataclasses import dataclass, field, replace
from enum import StrEnum

import numpy as np
from numpy.typing import NDArray
from skimage.morphology import closing, disk, opening, remove_small_objects

from acorn_image.core.correction import Correction, correct
from acorn_image.core.errors import AnalysisError, require
from acorn_image.core.images import Image
from acorn_image.core.threshold import Mode, Threshold, find_threshold, texture

_STRICT_OFFSET_PCT = 1.0
"""Threshold offset that the noise of a typical empty background stays below."""


class Orientation(StrEnum):
    """Direction in which the wound runs across the image."""

    VERTICAL = "Vertical"
    HORIZONTAL = "Horizontal"


@dataclass(frozen=True, kw_only=True)
class FreeSpaceParams:
    """Settings shared by the wound healing and confluence assays.

    Attributes:
        correction: Image correction.
        mode: What distinguishes cells from the background.
        threshold: How the threshold is chosen.
        offset_pct: Shift of the threshold, in percent of the value range.
        smoothing_radius: Radius in pixels of the details to smooth away.
        min_free_area_pct: Free areas smaller than this share of the image are
            treated as gaps between cells and ignored.
        min_cell_area_pct: Cell areas smaller than this share of the image are
            treated as debris in the free space and ignored.
    """

    correction: Correction = field(
        default_factory=lambda: Correction(contrast=1.2, blur_radius=1, equalize=True)
    )
    mode: Mode = Mode.BORDERS
    threshold: Threshold = Threshold.MEAN
    offset_pct: float = 0.0
    smoothing_radius: int = 6
    min_free_area_pct: float = 1.5
    min_cell_area_pct: float = 7.0

    def __post_init__(self) -> None:
        """Check the ranges."""
        require(-100 <= self.offset_pct <= 100, "Offset must be within ±100%.")
        require(self.smoothing_radius >= 0, "Smoothing radius cannot be negative.")
        for value in (self.min_free_area_pct, self.min_cell_area_pct):
            require(0 <= value <= 100, "Minimum areas must be between 0 and 100%.")


@dataclass(frozen=True, kw_only=True)
class WoundParams(FreeSpaceParams):
    """Settings of the wound healing assay, in addition to the shared ones.

    Attributes:
        orientation: Direction in which the wound runs, needed for its width.
        pixel_size_um: Size of one pixel in micrometres, if known.
    """

    orientation: Orientation = Orientation.VERTICAL
    pixel_size_um: float | None = None

    def __post_init__(self) -> None:
        """Check the ranges."""
        super().__post_init__()
        require(
            self.pixel_size_um is None or self.pixel_size_um > 0,
            "Pixel size must be above 0.",
        )


@dataclass(frozen=True, kw_only=True)
class ConfluenceParams(FreeSpaceParams):
    """Settings of the confluence assay: the shared ones with other defaults.

    The areas are finer, and local contrast is not evened out, because this
    amplifies the noise between sparse cells until it looks like texture.
    """

    correction: Correction = field(
        default_factory=lambda: Correction(contrast=1.2, blur_radius=1)
    )
    smoothing_radius: int = 3
    min_free_area_pct: float = 0.1
    min_cell_area_pct: float = 0.05


@dataclass(frozen=True, eq=False)
class FreeSpaceResult:
    """Outcome shared by both assays.

    Attributes:
        corrected: The image after correction.
        signal: The values compared with the threshold.
        threshold: The threshold used.
        free: True where there are no cells.
    """

    corrected: NDArray[np.uint8]
    signal: NDArray[np.generic]
    threshold: float
    free: NDArray[np.bool_]

    @property
    def regions(self) -> NDArray[np.bool_]:
        """The areas to outline on the image."""
        return self.free

    def signal_row(self, position_pct: float) -> NDArray[np.generic]:
        """Return the signal along the row at this share of the image height."""
        height = self.signal.shape[0]
        row = int(height * position_pct / 100)
        values: NDArray[np.generic] = self.signal[min(max(row, 0), height - 1)]
        return values


@dataclass(frozen=True, eq=False)
class WoundResult(FreeSpaceResult):
    """Wound measurements.

    Attributes:
        area_pct: Share of the image taken by the wound.
        width_px: Mean width: the wound area divided by the image side along
            which the wound runs.
        area_um2: Wound area, if the pixel size is known.
        width_um: Mean width, if the pixel size is known.
    """

    area_pct: float
    width_px: float
    area_um2: float | None = None
    width_um: float | None = None

    def measurements(self) -> dict[str, float]:
        """Return the numbers to put in a report."""
        values = {"wound_area_pct": self.area_pct, "wound_width_px": self.width_px}
        if self.area_um2 is not None and self.width_um is not None:
            values["wound_area_um2"] = self.area_um2
            values["wound_width_um"] = self.width_um
        return values


@dataclass(frozen=True, eq=False)
class ConfluenceResult(FreeSpaceResult):
    """Confluence measurements.

    Attributes:
        confluence_pct: Share of the image covered by cells.
        needs_check: Whether the cells hardly stand out from the background. The
            confluence may then be far too high, mostly because the image is
            nearly empty.
    """

    confluence_pct: float
    needs_check: bool = False

    def measurements(self) -> dict[str, float]:
        """Return the numbers to put in a report."""
        return {
            "confluence_pct": self.confluence_pct,
            "needs_check": self.needs_check,
        }


def analyze_wound(image: Image, params: WoundParams) -> WoundResult:
    """Find the wound and measure its area and mean width."""
    found = _find_free_space(image, params)
    area_px = int(found.free.sum())
    vertical = params.orientation is Orientation.VERTICAL
    width_px = area_px / (image.height if vertical else image.width)
    scale = params.pixel_size_um
    return WoundResult(
        found.corrected,
        found.signal,
        found.threshold,
        found.free,
        area_pct=100 * area_px / found.free.size,
        width_px=width_px,
        area_um2=None if scale is None else area_px * scale**2,
        width_um=None if scale is None else width_px * scale,
    )


def analyze_confluence(image: Image, params: ConfluenceParams) -> ConfluenceResult:
    """Measure the share of the image covered by cells."""
    found = _find_free_space(image, params)
    confluence_pct = _covered_pct(found)
    return ConfluenceResult(
        found.corrected,
        found.signal,
        found.threshold,
        found.free,
        confluence_pct=confluence_pct,
        needs_check=_may_be_noise(image, params, confluence_pct),
    )


def _covered_pct(found: FreeSpaceResult) -> float:
    return 100 - 100 * int(found.free.sum()) / found.free.size


def _may_be_noise(
    image: Image, params: ConfluenceParams, confluence_pct: float
) -> bool:
    """Return whether most of the cells vanish in a slightly stricter analysis.

    The threshold is relative to the image, so if there are hardly any cells, the
    noise of the background exceeds it.
    """
    if params.mode is not Mode.BORDERS:
        return False
    strict = replace(
        params,
        offset_pct=max(params.offset_pct, _STRICT_OFFSET_PCT),
        correction=replace(params.correction, equalize=False),
    )
    if strict == params:
        return False
    try:
        return _covered_pct(_find_free_space(image, strict)) < confluence_pct / 2
    except AnalysisError:  # the threshold may not exist without equalisation
        return False


def _find_free_space(image: Image, params: FreeSpaceParams) -> FreeSpaceResult:
    corrected = correct(image, params.correction)
    borders = params.mode is Mode.BORDERS
    signal: NDArray[np.generic] = texture(corrected) if borders else corrected
    threshold = find_threshold(signal, params.threshold, params.offset_pct)
    values = signal.astype(np.float64)
    cells = values > threshold if borders else values <= threshold
    footprint = disk(params.smoothing_radius)
    cells = opening(closing(cells, footprint), footprint)
    cells = _drop_small(cells, params.min_cell_area_pct)
    free = _drop_small(~cells, params.min_free_area_pct)
    return FreeSpaceResult(corrected, signal, threshold, free)


def _drop_small(mask: NDArray[np.bool_], min_area_pct: float) -> NDArray[np.bool_]:
    """Remove connected areas smaller than a share of the image."""
    min_size = round(mask.size * min_area_pct / 100)
    if min_size <= 1:
        return mask
    kept: NDArray[np.bool_] = remove_small_objects(mask, max_size=min_size - 1)
    return kept
