"""Drawing results on top of the analysed image."""

from pathlib import Path

import numpy as np
from numpy.typing import NDArray
from PIL import Image as PILImage
from scipy import ndimage as ndi
from skimage.segmentation import find_boundaries

from acorn_image.core.errors import require
from acorn_image.core.images import Image

RED = (255, 0, 0)


def draw_outline(
    image: Image,
    regions: NDArray[np.bool_] | NDArray[np.int32],
    width: int = 1,
    color: tuple[int, int, int] = RED,
) -> NDArray[np.uint8]:
    """Return an RGB copy of ``image`` with the edges of ``regions`` drawn on it."""
    require(width >= 1, "Outline width must be at least 1 pixel.")
    edges: NDArray[np.bool_] = find_boundaries(regions.astype(np.int32), mode="inner")
    if width > 1:
        edges = ndi.maximum_filter(edges, size=width)
    outlined = image.as_rgb()
    outlined[edges] = color
    return outlined


def save_image(pixels: NDArray[np.uint8], path: Path) -> None:
    """Save pixels to a file whose extension selects the format."""
    PILImage.fromarray(pixels).save(path, quality=95)
