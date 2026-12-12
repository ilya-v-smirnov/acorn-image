"""Sample images and the settings they were analysed with in 2019."""

from pathlib import Path

import numpy as np
from PIL import Image
from scipy import ndimage as ndi

SAMPLES = Path(__file__).resolve().parent.parent / "Sample Images"

WOUND_REPORT_SETTINGS = {"disk_radius": 6, "min_objects": 7, "min_wound": 7}

# The original cell photographs are lost. Only copies with one-pixel red outlines
# survive, together with the 2019 report that states the numbers below.
CELLS = {
    "03": {
        "outlined": "03_counter_000.jpg",
        "legacy_settings": {
            "channel": "Green", "inverse": False, "binary_filter": "Minimum",
            "mask_filter": "Otsu", "offset_mask": 0, "min_dist": 3,
            "disk_radius": 3, "size_thresh": 25},
        "reported_cells": 2016,
        "reported_objects": 2074,
    },
    "04": {
        "outlined": "04_counter_000.jpg",
        "legacy_settings": {
            "channel": "BW", "inverse": True, "binary_filter": "Otsu",
            "mask_filter": "Otsu", "offset_mask": -14, "min_dist": 8,
            "disk_radius": 15, "size_thresh": 200},
        "reported_cells": 435,
        "reported_objects": 444,
    },
}  # fmt: skip


def restored_cells(name: str) -> Image.Image:
    """Approximate a lost photograph by painting over the outlines.

    Outline pixels take the value of the nearest pixel that is not an outline,
    so counts come close to the 2019 report but cannot match it exactly.
    """
    path = SAMPLES / "Cells" / "Results" / str(CELLS[name]["outlined"])
    with Image.open(path) as image:
        red, green, blue = np.moveaxis(np.asarray(image).astype(int), -1, 0)
    fluorescent = name == "03"
    redness = red if fluorescent else red - (green + blue) // 2
    nearest = ndi.distance_transform_edt(
        redness > 60, return_distances=False, return_indices=True
    )
    restored = green[tuple(nearest)].astype(np.uint8)
    if not fluorescent:
        return Image.fromarray(restored)
    empty = np.zeros_like(restored)
    return Image.fromarray(np.dstack([empty, restored, empty]))
