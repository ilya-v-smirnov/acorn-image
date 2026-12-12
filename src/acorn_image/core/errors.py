"""Errors whose messages are written for the person running an analysis."""


class AcornError(Exception):
    """Base class for all errors raised on purpose by the analysis core."""


class ImageLoadError(AcornError):
    """The file is not an image that can be analysed."""


class ParameterError(AcornError, ValueError):
    """An analysis setting is outside its valid range."""


class AnalysisError(AcornError):
    """The analysis cannot be carried out on this image with these settings."""


def require(condition: bool, message: str) -> None:
    """Raise ``ParameterError`` with ``message`` unless ``condition`` holds."""
    if not condition:
        raise ParameterError(message)
