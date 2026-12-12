"""Finding images and choosing names for saved files."""

from itertools import count
from pathlib import Path

IMAGE_EXTENSIONS = frozenset({".jpg", ".jpeg", ".png", ".tif", ".tiff", ".bmp"})


def find_images(folder: Path, recursive: bool = False) -> list[Path]:
    """Return the images in ``folder``, sorted by path."""
    candidates = folder.rglob("*") if recursive else folder.iterdir()
    return sorted(
        path
        for path in candidates
        if path.suffix.lower() in IMAGE_EXTENSIONS and path.is_file()
    )


def unused_path(folder: Path, stem: str, suffix: str) -> Path:
    """Return ``folder/stem_000.suffix``, or the next number that is not taken."""
    paths = (folder / f"{stem}_{number:03d}{suffix}" for number in count())
    return next(path for path in paths if not path.exists())
