"""Collecting measurements and saving them as CSV."""

import csv
import math
from collections.abc import Mapping
from dataclasses import fields, is_dataclass
from enum import Enum
from pathlib import Path

type Value = str | int | float | bool | None
type Row = dict[str, Value]


class CsvStyle(Enum):
    """Separators used in a CSV file, as ``(field, decimal)``."""

    INTERNATIONAL = (",", ".")
    """For most programs, and Excel in English."""

    EUROPEAN = (";", ",")
    """For Excel in languages that write decimals with a comma."""


class Report:
    """An ordered table of measurements, one row per analysed image."""

    def __init__(self) -> None:
        """Create an empty report."""
        self._rows: list[Row] = []

    def __len__(self) -> int:
        """Return the number of rows."""
        return len(self._rows)

    @property
    def rows(self) -> list[Row]:
        """Copies of the rows, in the order they were added."""
        return [dict(row) for row in self._rows]

    @property
    def columns(self) -> list[str]:
        """Every column that occurs in the rows, in order of first appearance."""
        return list(dict.fromkeys(column for row in self._rows for column in row))

    def add(
        self, path: Path, params: object, measurements: Mapping[str, float]
    ) -> bool:
        """Add a row unless the same one is already there.

        Args:
            path: The analysed image.
            params: The settings used, as a dataclass.
            measurements: The results.

        Returns:
            Whether the row was added.
        """
        row: Row = {"file": str(path), **measurements, **flatten(params)}
        if any(_same(row, existing) for existing in self._rows):
            return False
        self._rows.append(row)
        return True

    def clear(self) -> None:
        """Remove all rows."""
        self._rows.clear()

    def save_csv(self, path: Path, style: CsvStyle = CsvStyle.INTERNATIONAL) -> None:
        """Write the report to a file. The report itself does not change."""
        delimiter, decimal = style.value
        columns = self.columns
        # The byte order mark makes Excel read non-Latin file names correctly.
        with path.open("w", newline="", encoding="utf-8-sig") as file:
            writer = csv.writer(file, delimiter=delimiter)
            writer.writerow(columns)
            for row in self._rows:
                writer.writerow(
                    [format_value(row.get(column), decimal) for column in columns]
                )


def flatten(params: object) -> Row:
    """Turn a settings dataclass, including nested ones, into a flat row."""
    if not is_dataclass(params):
        raise TypeError(f"Expected a dataclass, got {type(params).__name__}.")
    row: Row = {}
    for field in fields(params):
        value = getattr(params, field.name)
        if is_dataclass(value):
            row.update(flatten(value))
        else:
            row[field.name] = value
    return row


def format_value(value: Value, decimal: str = ".") -> str:
    """Format a value for people, with at most four decimals."""
    if value is None or (isinstance(value, float) and math.isnan(value)):
        return ""
    if isinstance(value, float):
        return str(round(value, 4)).replace(".", decimal)
    return str(value)


def _same(first: Row, second: Row) -> bool:
    return first.keys() == second.keys() and all(
        # Comparing text makes NaN, the cell size of an empty image, equal itself.
        str(value) == str(second[key])
        for key, value in first.items()
    )
