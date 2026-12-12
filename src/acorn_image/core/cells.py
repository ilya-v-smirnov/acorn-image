"""Counting bright cells, including cells that touch each other."""

from dataclasses import dataclass, field

import numpy as np
from numpy.typing import NDArray
from scipy import ndimage as ndi
from skimage.feature import corner_peaks
from skimage.morphology import disk
from skimage.segmentation import watershed

from acorn_image.core.correction import Channel, Correction, correct
from acorn_image.core.errors import require
from acorn_image.core.images import Image
from acorn_image.core.threshold import Threshold, find_threshold

_MIN_RELATIVE_DEPTH = 0.1
"""Objects thinner than this share of the thickest one are ignored as noise."""


@dataclass(frozen=True, kw_only=True)
class CellCountParams:
    """Settings of the cell counter.

    Cells must be brighter than the background. Use ``Correction.invert`` for
    images with dark cells.

    Attributes:
        correction: Image correction.
        seed_threshold: How the threshold that separates cells is chosen.
        seed_offset_pct: Shift of that threshold, in percent of the value range.
        outline_threshold: How the threshold that outlines cells is chosen.
        outline_offset_pct: Shift of that threshold.
        min_distance: Minimum distance in pixels between the centres of two cells.
            Cells centred closer than this to the image edge are not counted.
        separation_radius: Radius in pixels within which a cell has one centre.
        min_cell_area: Objects with fewer pixels are counted as debris.
        pixel_size_um: Size of one pixel in micrometres, if known.
    """

    correction: Correction = field(
        default_factory=lambda: Correction(channel=Channel.GREEN)
    )
    seed_threshold: Threshold = Threshold.MINIMUM
    seed_offset_pct: float = 0.0
    outline_threshold: Threshold = Threshold.OTSU
    outline_offset_pct: float = 0.0
    min_distance: int = 3
    separation_radius: int = 3
    min_cell_area: int = 25
    pixel_size_um: float | None = None

    def __post_init__(self) -> None:
        """Check the ranges."""
        for offset in (self.seed_offset_pct, self.outline_offset_pct):
            require(-100 <= offset <= 100, "Offsets must be within ±100%.")
        require(self.min_distance >= 1, "Minimum distance must be at least 1 pixel.")
        require(self.separation_radius >= 1, "Separation radius must be at least 1.")
        require(self.min_cell_area >= 0, "Minimum cell area cannot be negative.")
        require(
            self.pixel_size_um is None or self.pixel_size_um > 0,
            "Pixel size must be above 0.",
        )


@dataclass(frozen=True, eq=False)
class CellCountResult:
    """Cell counts and sizes.

    Attributes:
        corrected: The image after correction.
        cells: Cell number of every pixel, 0 outside cells.
        debris: True where an object is too small to be a cell.
        cell_count: Number of cells.
        debris_count: Number of objects too small to be cells.
        mean_cell_area_px: Mean cell area, NaN if there are no cells.
        sd_cell_area_px: Population standard deviation of the cell area.
        covered_area_pct: Share of the image covered by the counted cells.
        mean_cell_area_um2: Mean cell area, if the pixel size is known.
        sd_cell_area_um2: Its standard deviation, if the pixel size is known.
    """

    corrected: NDArray[np.uint8]
    cells: NDArray[np.int32]
    debris: NDArray[np.bool_]
    cell_count: int
    debris_count: int
    mean_cell_area_px: float
    sd_cell_area_px: float
    covered_area_pct: float
    mean_cell_area_um2: float | None = None
    sd_cell_area_um2: float | None = None

    @property
    def regions(self) -> NDArray[np.int32]:
        """The areas to outline on the image."""
        return self.cells

    def measurements(self) -> dict[str, float]:
        """Return the numbers to put in a report."""
        values: dict[str, float] = {
            "cell_count": self.cell_count,
            "debris_count": self.debris_count,
            "mean_cell_area_px": self.mean_cell_area_px,
            "sd_cell_area_px": self.sd_cell_area_px,
            "covered_area_pct": self.covered_area_pct,
        }
        if self.mean_cell_area_um2 is not None and self.sd_cell_area_um2 is not None:
            values["mean_cell_area_um2"] = self.mean_cell_area_um2
            values["sd_cell_area_um2"] = self.sd_cell_area_um2
        return values


def count_cells(image: Image, params: CellCountParams) -> CellCountResult:
    """Count cells with a watershed grown from the centres of bright areas."""
    corrected = correct(image, params.correction)
    values = corrected.astype(np.float64)
    seeds = values > find_threshold(
        corrected, params.seed_threshold, params.seed_offset_pct
    )
    outlines = values > find_threshold(
        corrected, params.outline_threshold, params.outline_offset_pct
    )
    labels = _split_objects(seeds, outlines, params)

    areas = np.bincount(labels.ravel())
    areas[0] = 0  # the background
    is_object = areas > 0
    is_cell = is_object & (areas >= params.min_cell_area)
    is_debris = is_object & ~is_cell
    cell_areas = areas[is_cell]
    found = cell_areas.size > 0
    mean = float(cell_areas.mean()) if found else float("nan")
    sd = float(cell_areas.std()) if found else float("nan")
    scale = params.pixel_size_um
    return CellCountResult(
        corrected=corrected,
        cells=np.where(is_cell[labels], labels, 0).astype(np.int32),
        debris=is_debris[labels],
        cell_count=int(is_cell.sum()),
        debris_count=int(is_debris.sum()),
        mean_cell_area_px=mean,
        sd_cell_area_px=sd,
        covered_area_pct=100 * int(cell_areas.sum()) / labels.size,
        mean_cell_area_um2=None if scale is None else mean * scale**2,
        sd_cell_area_um2=None if scale is None else sd * scale**2,
    )


def _split_objects(
    seeds: NDArray[np.bool_], outlines: NDArray[np.bool_], params: CellCountParams
) -> NDArray[np.int32]:
    """Number the objects, 0 being the background."""
    depth = ndi.distance_transform_edt(seeds)
    centres = corner_peaks(
        depth,
        min_distance=params.min_distance,
        footprint=disk(params.separation_radius),
        threshold_rel=_MIN_RELATIVE_DEPTH,
    )
    is_centre = np.zeros(seeds.shape, dtype=bool)
    is_centre[tuple(centres.T)] = True
    markers, _ = ndi.label(is_centre)
    labels: NDArray[np.int32] = watershed(
        -depth, markers, mask=outlines, watershed_line=True
    )
    return labels
