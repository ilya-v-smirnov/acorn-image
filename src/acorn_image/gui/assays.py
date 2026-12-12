"""What the interface needs to know about each assay."""

from collections.abc import Callable, Sequence
from dataclasses import dataclass
from typing import Any

import numpy as np
from numpy.typing import NDArray

from acorn_image.core import (
    CellCountParams,
    CellCountResult,
    Channel,
    ConfluenceParams,
    ConfluenceResult,
    Image,
    Mode,
    Orientation,
    Threshold,
    WoundParams,
    WoundResult,
    analyze_confluence,
    analyze_wound,
    count_cells,
)
from acorn_image.gui.settings_form import Choice, Field, Flag, Number, Section

type AnyResult = WoundResult | ConfluenceResult | CellCountResult


@dataclass(frozen=True)
class Assay:
    """An analysis together with its presentation.

    Attributes:
        title: Name shown to the user.
        suffix: Ending of the names of saved files.
        params_type: The settings dataclass.
        analyze: The analysis.
        sections: Layout of the settings form.
        summary: Turns a result into pairs of a label and a formatted value.
        mask: Turns a result into a gray image of the detected areas.
        outline_width: Default width of the outline in pixels.
        has_profile: Whether the signal along an image row can be plotted.
        warning: Returns what to check if a result is doubtful.
    """

    title: str
    suffix: str
    params_type: type[Any]
    analyze: Callable[[Image, Any], AnyResult]
    sections: Sequence[Section]
    summary: Callable[[Any], list[tuple[str, str]]]
    mask: Callable[[Any], NDArray[np.uint8]]
    outline_width: int
    has_profile: bool
    warning: Callable[[Any], str | None] = lambda result: None


_PIXEL_SIZE = Number(
    "Pixel size",
    "Size of one pixel in the sample. Set it to get results in micrometres.",
    0,
    1000,
    0.01,
    4,
    "µm",
    optional=True,
)


def _correction(*extra: tuple[str, Field]) -> Section:
    return (
        "Image correction",
        {
            "channel": Choice(
                "Channel",
                "Part of a colour image to analyse. Gray is the brightness. "
                "Gray images ignore this setting.",
                Channel,
            ),
            "brightness": Number(
                "Brightness", "1 leaves the image unchanged.", 0.1, 20, 0.1, 1
            ),
            "contrast": Number(
                "Contrast", "1 leaves the image unchanged.", 0.1, 20, 0.1, 1
            ),
            "blur_radius": Number(
                "Blur radius",
                "Smooths out noise before the analysis.",
                0,
                25,
                unit="px",
            ),
            "invert": Flag("Invert", "Swaps dark and light."),
            **dict(extra),
        },
    )


def _free_space(title: str) -> Section:
    return (
        title,
        {
            "mode": Choice(
                "Cells differ by",
                "Borders: cells have texture, for unstained cells. "
                "Contrast: cells are darker than the background, for stained cells.",
                Mode,
            ),
            "threshold": Choice(
                "Threshold",
                "How the limit between cells and free space is set.",
                Threshold,
            ),
            "offset_pct": Number(
                "Threshold offset",
                "Raises or lowers the threshold. In Borders mode, small changes "
                "have a large effect.",
                -50,
                50,
                0.5,
                1,
                "%",
            ),
            "smoothing_radius": Number(
                "Smoothing radius",
                "Gaps and specks thinner than this are smoothed away.",
                0,
                25,
                unit="px",
            ),
            "min_free_area_pct": Number(
                "Min. free area",
                "Smaller free areas are treated as gaps between cells. "
                "Percent of the image.",
                0,
                80,
                0.05,
                2,
                "%",
            ),
            "min_cell_area_pct": Number(
                "Min. cell area",
                "Smaller cell areas are treated as debris. Percent of the image.",
                0,
                80,
                0.05,
                2,
                "%",
            ),
        },
    )


_EQUALIZE = (
    "equalize",
    Flag("Even out local contrast", "Helps when the lighting is uneven."),
)


def _length(pixels: float, micrometres: float | None) -> str:
    return f"{pixels:.1f} px" if micrometres is None else f"{micrometres:.1f} µm"


def _wound_summary(result: WoundResult) -> list[tuple[str, str]]:
    summary = [
        ("Wound area", f"{result.area_pct:.1f} %"),
        ("Mean width", _length(result.width_px, result.width_um)),
    ]
    if result.area_um2 is not None:
        summary.append(("Wound area", f"{result.area_um2:.0f} µm²"))
    return summary


def _confluence_summary(result: ConfluenceResult) -> list[tuple[str, str]]:
    return [("Confluence", f"{result.confluence_pct:.1f} %")]


def _confluence_warning(result: ConfluenceResult) -> str | None:
    if not result.needs_check:
        return None
    return (
        "This may be far too high, because the cells hardly stand out from the "
        "background. Check the outline. If it includes empty areas, raise the "
        "threshold offset to 1 % and do not even out local contrast."
    )


def _cell_summary(result: CellCountResult) -> list[tuple[str, str]]:
    mean, sd, unit = result.mean_cell_area_px, result.sd_cell_area_px, "px"
    if result.mean_cell_area_um2 is not None and result.sd_cell_area_um2 is not None:
        mean, sd, unit = result.mean_cell_area_um2, result.sd_cell_area_um2, "µm²"
    return [
        ("Cells", str(result.cell_count)),
        ("Debris", str(result.debris_count)),
        (
            "Cell area, mean ± SD",
            f"{mean:.1f} ± {sd:.1f} {unit}" if result.cell_count else "No cells",
        ),
        ("Covered area", f"{result.covered_area_pct:.1f} %"),
    ]


def _cells_white(result: WoundResult | ConfluenceResult) -> NDArray[np.uint8]:
    return np.where(result.free, 0, 255).astype(np.uint8)


def _debris_gray(result: CellCountResult) -> NDArray[np.uint8]:
    mask = np.where(result.cells > 0, 255, 0)
    return np.where(result.debris, 110, mask).astype(np.uint8)


ASSAYS = (
    Assay(
        title="Wound healing",
        suffix="wound",
        params_type=WoundParams,
        analyze=analyze_wound,
        sections=(
            (
                "Wound",
                {
                    "orientation": Choice(
                        "Wound runs",
                        "Needed to calculate the mean width of the wound.",
                        Orientation,
                    ),
                    "pixel_size_um": _PIXEL_SIZE,
                },
            ),
            _free_space("Detection"),
            _correction(_EQUALIZE),
        ),
        summary=_wound_summary,
        mask=_cells_white,
        outline_width=3,
        has_profile=True,
    ),
    Assay(
        title="Confluence",
        suffix="confluence",
        params_type=ConfluenceParams,
        analyze=analyze_confluence,
        sections=(_free_space("Detection"), _correction(_EQUALIZE)),
        summary=_confluence_summary,
        mask=_cells_white,
        outline_width=3,
        has_profile=True,
        warning=_confluence_warning,
    ),
    Assay(
        title="Cell counter",
        suffix="cells",
        params_type=CellCountParams,
        analyze=count_cells,
        sections=(
            (
                "Cells",
                {
                    "min_cell_area": Number(
                        "Min. cell area",
                        "Smaller objects are counted as debris.",
                        0,
                        100_000,
                        5,
                        unit="px",
                    ),
                    "pixel_size_um": _PIXEL_SIZE,
                },
            ),
            (
                "Separating touching cells",
                {
                    "seed_threshold": Choice(
                        "Threshold",
                        "How the limit that splits cells is set. Minimum needs a "
                        "clear difference between cells and background.",
                        Threshold,
                    ),
                    "seed_offset_pct": Number(
                        "Threshold offset", "Raises or lowers it.", -50, 50, unit="%"
                    ),
                    "min_distance": Number(
                        "Min. distance",
                        "Smallest distance between the centres of two cells. Cells "
                        "centred closer than this to the image edge are not counted.",
                        1,
                        50,
                        unit="px",
                    ),
                    "separation_radius": Number(
                        "Separation radius",
                        "Increase it if single cells are split into parts.",
                        1,
                        25,
                        unit="px",
                    ),
                },
            ),
            (
                "Outlining cells",
                {
                    "outline_threshold": Choice(
                        "Threshold",
                        "How the limit between cells and background is set.",
                        Threshold,
                    ),
                    "outline_offset_pct": Number(
                        "Threshold offset",
                        "Lower it if the outlines are too tight.",
                        -50,
                        50,
                        unit="%",
                    ),
                },
            ),
            _correction(_EQUALIZE),
        ),
        summary=_cell_summary,
        mask=_debris_gray,
        outline_width=1,
        has_profile=False,
    ),
)
