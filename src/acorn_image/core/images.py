"""Reading microscopy images from disk."""

from dataclasses import dataclass
from pathlib import Path

import numpy as np
from numpy.typing import NDArray
from PIL import Image as PILImage
from PIL import UnidentifiedImageError

from acorn_image.core.errors import ImageLoadError

_EIGHT_BIT_GRAY = {"1", "L", "LA"}
_HIGH_DEPTH_GRAY = {"I", "F"}


@dataclass(frozen=True, eq=False)
class Image:
    """An 8-bit image: ``(height, width)`` if gray, ``(height, width, 3)`` if RGB.

    Attributes:
        pixels: Pixel values.
        path: The file the pixels came from, if any.
    """

    pixels: NDArray[np.uint8]
    path: Path | None = None

    def __post_init__(self) -> None:
        """Reject arrays of the wrong type or shape."""
        shape = self.pixels.shape
        is_gray = len(shape) == 2
        is_rgb = len(shape) == 3 and shape[2] == 3
        if self.pixels.dtype != np.uint8 or not (is_gray or is_rgb) or 0 in shape:
            raise ImageLoadError(
                f"Expected an 8-bit gray or RGB image, got {self.pixels.dtype} "
                f"with shape {shape}."
            )

    @property
    def is_gray(self) -> bool:
        """Whether the image has a single channel."""
        return self.pixels.ndim == 2

    @property
    def height(self) -> int:
        """Height in pixels."""
        return int(self.pixels.shape[0])

    @property
    def width(self) -> int:
        """Width in pixels."""
        return int(self.pixels.shape[1])

    def as_rgb(self) -> NDArray[np.uint8]:
        """Return a new RGB copy of the pixels."""
        if self.is_gray:
            return np.repeat(self.pixels[..., np.newaxis], 3, axis=2)
        return self.pixels.copy()


def load_image(path: str | Path) -> Image:
    """Load an image file.

    Gray images deeper than 8 bits, common in microscopy TIFF files, are stretched
    so that their darkest pixel becomes 0 and their brightest becomes 255.
    Transparency is discarded.

    Raises:
        ImageLoadError: The file is missing, damaged, of an unknown format, or
            holds several frames.
    """
    path = Path(path)
    try:
        with PILImage.open(path) as file:
            frames = getattr(file, "n_frames", 1)
            if frames > 1:
                raise ImageLoadError(
                    f"{path.name} holds {frames} frames. "
                    "Export the frame to be analysed as a separate image."
                )
            pixels = _to_eight_bit(file)
    except UnidentifiedImageError as error:
        raise ImageLoadError(
            f"Cannot read {path.name}. It is damaged or not an image."
        ) from error
    except (OSError, SyntaxError, ValueError, PILImage.DecompressionBombError) as error:
        raise ImageLoadError(f"Cannot read {path.name} as an image: {error}") from error
    return Image(pixels, path)


def _to_eight_bit(file: PILImage.Image) -> NDArray[np.uint8]:
    if file.mode in _HIGH_DEPTH_GRAY or file.mode.startswith("I;"):
        return _stretch(np.asarray(file).astype(np.float64))
    mode = "L" if file.mode in _EIGHT_BIT_GRAY else "RGB"
    return np.array(file.convert(mode), dtype=np.uint8)


def _stretch(values: NDArray[np.float64]) -> NDArray[np.uint8]:
    if not np.isfinite(values).all():
        raise ValueError("it contains undefined pixel values")
    low, high = values.min(), values.max()
    if low == high:
        return np.zeros(values.shape, dtype=np.uint8)
    return np.round((values - low) / (high - low) * 255).astype(np.uint8)
