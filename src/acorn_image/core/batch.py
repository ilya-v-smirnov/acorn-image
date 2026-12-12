"""Analysing many images without stopping at the ones that fail."""

from collections.abc import Callable, Iterable, Iterator
from dataclasses import dataclass
from pathlib import Path

from acorn_image.core.errors import AcornError
from acorn_image.core.images import Image, load_image


@dataclass(frozen=True, eq=False)
class BatchItem[Result]:
    """Outcome for one image: either ``result`` or ``error`` is set.

    Attributes:
        path: The image file.
        result: The analysis result, if it succeeded.
        error: What went wrong, if it did not.
        image: The analysed image, if it could be read.
    """

    path: Path
    result: Result | None = None
    error: str | None = None
    image: Image | None = None


def run_batch[Params, Result](
    paths: Iterable[Path],
    analyze: Callable[[Image, Params], Result],
    params: Params,
) -> Iterator[BatchItem[Result]]:
    """Analyse images one by one, yielding each outcome as soon as it is ready.

    Nothing is computed until the next item is requested, so a caller can show
    progress between items or stop early.
    """
    for path in paths:
        image = None
        try:
            image = load_image(path)
            result = analyze(image, params)
        except AcornError as error:
            yield BatchItem(path, error=str(error), image=image)
        except Exception as error:  # one bad image must not lose the others
            message = f"Unexpected {type(error).__name__}: {error}"
            yield BatchItem(path, error=message, image=image)
        else:
            yield BatchItem(path, result=result, image=image)
