"""Image analysis without any user interface.

Typical use::

    from acorn_image.core import WoundParams, analyze_wound, load_image

    result = analyze_wound(load_image("scratch.tif"), WoundParams())
    print(result.area_pct)
"""

from acorn_image.core.batch import BatchItem, run_batch
from acorn_image.core.cells import CellCountParams, CellCountResult, count_cells
from acorn_image.core.correction import Channel, Correction, correct
from acorn_image.core.errors import (
    AcornError,
    AnalysisError,
    ImageLoadError,
    ParameterError,
)
from acorn_image.core.files import IMAGE_EXTENSIONS, find_images, unused_path
from acorn_image.core.images import Image, load_image
from acorn_image.core.overlay import draw_outline, outline_mask, save_image
from acorn_image.core.report import CsvStyle, Report
from acorn_image.core.threshold import Mode, Threshold
from acorn_image.core.wound import (
    ConfluenceParams,
    ConfluenceResult,
    Orientation,
    WoundParams,
    WoundResult,
    analyze_confluence,
    analyze_wound,
)

__all__ = [
    "IMAGE_EXTENSIONS",
    "AcornError",
    "AnalysisError",
    "BatchItem",
    "CellCountParams",
    "CellCountResult",
    "Channel",
    "ConfluenceParams",
    "ConfluenceResult",
    "Correction",
    "CsvStyle",
    "Image",
    "ImageLoadError",
    "Mode",
    "Orientation",
    "ParameterError",
    "Report",
    "Threshold",
    "WoundParams",
    "WoundResult",
    "analyze_confluence",
    "analyze_wound",
    "correct",
    "count_cells",
    "draw_outline",
    "find_images",
    "load_image",
    "outline_mask",
    "run_batch",
    "save_image",
    "unused_path",
]
