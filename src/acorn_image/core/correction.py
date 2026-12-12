"""Channel selection and tone correction applied before segmentation."""

from dataclasses import dataclass
from enum import StrEnum

import numpy as np
from numpy.typing import NDArray
from PIL import Image as PILImage
from PIL import ImageEnhance, ImageFilter, ImageOps
from skimage.exposure import equalize_adapthist

from acorn_image.core.errors import require
from acorn_image.core.images import Image


class Channel(StrEnum):
    """The part of a colour image to analyse. Gray images ignore this setting."""

    GRAY = "Gray"
    RED = "Red"
    GREEN = "Green"
    BLUE = "Blue"


@dataclass(frozen=True, kw_only=True)
class Correction:
    """Image correction settings.

    Attributes:
        channel: Channel to analyse. ``Gray`` is the perceived brightness.
        brightness: Brightness factor, 1 leaves the image unchanged.
        contrast: Contrast factor, 1 leaves the image unchanged.
        blur_radius: Radius of the Gaussian blur in pixels.
        invert: Swap dark and light before the other corrections.
        equalize: Even out local contrast with adaptive histogram equalisation.
    """

    channel: Channel = Channel.GRAY
    brightness: float = 1.0
    contrast: float = 1.0
    blur_radius: float = 0.0
    invert: bool = False
    equalize: bool = False

    def __post_init__(self) -> None:
        """Check the ranges."""
        require(self.brightness > 0, "Brightness must be above 0.")
        require(self.contrast > 0, "Contrast must be above 0.")
        require(self.blur_radius >= 0, "Blur radius cannot be negative.")


def correct(image: Image, settings: Correction) -> NDArray[np.uint8]:
    """Return the selected channel of ``image`` after tone correction."""
    channel = PILImage.fromarray(_select(image, settings.channel))
    if settings.invert:
        channel = ImageOps.invert(channel)
    if settings.brightness != 1:
        channel = ImageEnhance.Brightness(channel).enhance(settings.brightness)
    if settings.contrast != 1:
        channel = ImageEnhance.Contrast(channel).enhance(settings.contrast)
    if settings.blur_radius:
        channel = channel.filter(ImageFilter.GaussianBlur(settings.blur_radius))
    corrected = np.array(channel, dtype=np.uint8)
    if settings.equalize:
        corrected = (equalize_adapthist(corrected) * 255).astype(np.uint8)
    return corrected


def _select(image: Image, channel: Channel) -> NDArray[np.uint8]:
    if image.is_gray:
        return image.pixels
    if channel is Channel.GRAY:
        return np.array(PILImage.fromarray(image.pixels).convert("L"), dtype=np.uint8)
    index = (Channel.RED, Channel.GREEN, Channel.BLUE).index(channel)
    return image.pixels[..., index]
