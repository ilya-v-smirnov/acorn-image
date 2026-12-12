"""The parts of the main window. They know nothing about each other."""

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from PySide6.QtCore import (
    QAbstractTableModel,
    QModelIndex,
    QPersistentModelIndex,
    QSize,
    Qt,
    Signal,
)
from PySide6.QtGui import QColor, QIcon, QPixmap
from PySide6.QtWidgets import (
    QCheckBox,
    QColorDialog,
    QComboBox,
    QFileDialog,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QListWidget,
    QListWidgetItem,
    QPushButton,
    QSpinBox,
    QStyle,
    QTableView,
    QVBoxLayout,
    QWidget,
)

from acorn_image.core import CellCountResult, Image, Report, outline_mask
from acorn_image.core.report import format_value
from acorn_image.gui.assays import AnyResult, Assay
from acorn_image.gui.image_view import ImageView, ProfilePlot


@dataclass(frozen=True)
class Mark:
    """How the analysis of an image went: well, unless there is a text."""

    error: str | None = None
    warning: str | None = None


class FilePanel(QWidget):
    """The list of images in the open folder."""

    open_clicked = Signal()
    recursive_toggled = Signal()
    current_changed = Signal()

    def __init__(self) -> None:
        """Create an empty list."""
        super().__init__()
        self._paths: list[Path] = []
        self._open = QPushButton("Open folder…")
        self._open.clicked.connect(self.open_clicked)
        self._folder = QLabel()
        self._folder.setWordWrap(True)
        self.recursive = QCheckBox("Include subfolders")
        self.recursive.toggled.connect(self.recursive_toggled)
        self.list = QListWidget()
        self.list.setIconSize(QSize(14, 14))
        self.list.setTextElideMode(Qt.TextElideMode.ElideMiddle)
        self.list.currentItemChanged.connect(self.current_changed)
        self._count = QLabel()
        layout = QVBoxLayout(self)
        for widget in (
            self._open,
            self._folder,
            self.recursive,
            self.list,
            self._count,
        ):
            layout.addWidget(widget)

    def set_images(self, folder: Path, paths: Sequence[Path]) -> None:
        """Show these images and select the first one."""
        self._folder.setText(folder.name or str(folder))
        self._folder.setToolTip(str(folder))
        self.list.blockSignals(True)
        self.list.clear()
        self._paths = list(paths)
        for path in paths:
            self.list.addItem(QListWidgetItem(str(path.relative_to(folder))))
        self.list.setCurrentRow(0)
        self.list.blockSignals(False)
        self._count.setText(f"{len(paths)} image{'' if len(paths) == 1 else 's'}")
        self.current_changed.emit()

    def current(self) -> Path | None:
        """Return the selected image."""
        row = self.list.currentRow()
        return None if row < 0 else self._paths[row]

    def paths(self) -> list[Path]:
        """Return all images in the list."""
        return list(self._paths)

    def select_quietly(self, path: Path) -> None:
        """Select an image without announcing it."""
        self.list.blockSignals(True)
        self.list.setCurrentRow(self._paths.index(path))
        self.list.blockSignals(False)

    def set_marks(self, marks: Mapping[Path, Mark]) -> None:
        """Mark the analysed images."""
        for row, path in enumerate(self._paths):
            item = self.list.item(row)
            item.setIcon(QIcon())
            item.setToolTip(str(path))
            if path in marks:
                self.mark(path, marks[path])

    def mark(self, path: Path, mark: Mark) -> None:
        """Mark one image as analysed, if it is in the list."""
        if path not in self._paths:
            return
        item = self.list.item(self._paths.index(path))
        pixmap = QStyle.StandardPixmap
        icon = pixmap.SP_DialogApplyButton
        if mark.error:
            icon = pixmap.SP_MessageBoxCritical
        elif mark.warning:
            icon = pixmap.SP_MessageBoxWarning
        item.setIcon(self.style().standardIcon(icon))
        item.setToolTip(mark.error or mark.warning or str(path))


class ViewPanel(QWidget):
    """The image with everything that can be shown on it."""

    ORIGINAL, CORRECTED, DETECTED = "Original", "Corrected", "Detected cells"

    def __init__(self) -> None:
        """Create an empty view."""
        super().__init__()
        self._assay: Assay | None = None
        self._image: Image | None = None
        self._result: AnyResult | None = None
        self._color = QColor(255, 0, 0)

        self.view = ImageView()
        self.plot = ProfilePlot()
        self.layer = QComboBox()
        self.layer.addItems([self.ORIGINAL, self.CORRECTED, self.DETECTED])
        self.outline = QCheckBox("Outline")
        self.outline.setChecked(True)
        self.outline_width = QSpinBox()
        self.outline_width.setRange(1, 50)
        self.outline_width.setSuffix(" px")
        self.outline_width.setToolTip("Width of the outline, also in saved images")
        self.color_button = QPushButton("Colour")
        self.color_button.setToolTip("Colour of the outline, also in saved images")
        self.profile = QCheckBox("Threshold profile")
        self.profile.setToolTip(
            "Plots the signal along the marked row. Drag the row to move it."
        )
        fit, actual = QPushButton("Fit"), QPushButton("100%")

        bar = QHBoxLayout()
        bar.addWidget(QLabel("Show"))
        for widget in (self.layer, self.outline, self.outline_width):
            bar.addWidget(widget)
        bar.addWidget(self.color_button)
        bar.addWidget(self.profile)
        bar.addStretch()
        bar.addWidget(fit)
        bar.addWidget(actual)
        layout = QVBoxLayout(self)
        layout.addLayout(bar)
        layout.addWidget(self.view, 1)
        layout.addWidget(self.plot)

        self.layer.currentIndexChanged.connect(self._refresh_layer)
        self.outline.toggled.connect(self._refresh_outline)
        self.outline_width.valueChanged.connect(self._refresh_outline)
        self.color_button.clicked.connect(self._choose_color)
        self.profile.toggled.connect(self._refresh_profile)
        self.view.row_moved.connect(self._refresh_plot)
        self.view.extent_changed.connect(self._align_plot)
        fit.clicked.connect(self.view.fit)
        actual.clicked.connect(self.view.show_actual_size)
        self._set_color(self._color)
        self._refresh()

    def set_assay(self, assay: Assay) -> None:
        """Prepare for the results of an assay."""
        self._assay = assay
        self._result = None
        self.outline_width.setValue(assay.outline_width)
        self._refresh()

    def set_image(self, image: Image, result: AnyResult | None = None) -> None:
        """Show an image and, if there is one, its result."""
        self._image, self._result = image, result
        self._refresh()

    def show_message(self, text: str) -> None:
        """Show a text in place of an image."""
        self._image = self._result = None
        self._refresh()
        self.view.show_message(text)

    def outline_color(self) -> tuple[int, int, int]:
        """Return the colour of the outline as red, green and blue."""
        return self._color.red(), self._color.green(), self._color.blue()

    def _refresh(self) -> None:
        has_result = self._result is not None
        if not has_result:
            self.layer.blockSignals(True)
            self.layer.setCurrentText(self.ORIGINAL)
            self.layer.blockSignals(False)
        self.layer.setEnabled(has_result)
        self.profile.setVisible(self._assay is not None and self._assay.has_profile)
        self._refresh_layer()
        self._refresh_outline()
        self._refresh_profile()

    def _refresh_layer(self) -> None:
        if self._image is None:
            return
        layer = self.layer.currentText()
        if self._result is None or self._assay is None or layer == self.ORIGINAL:
            self.view.show_pixels(self._image.pixels)
        elif layer == self.CORRECTED:
            self.view.show_pixels(self._result.corrected)
        else:
            self.view.show_pixels(self._assay.mask(self._result))

    def _refresh_outline(self) -> None:
        if self._result is None or not self.outline.isChecked():
            self.view.set_outline(None)
        else:
            mask = outline_mask(self._result.regions, self.outline_width.value())
            self.view.set_outline(mask, self._color)

    def _refresh_profile(self) -> None:
        wanted = self.profile.isChecked() and self.profile.isVisibleTo(self)
        visible = wanted and self._result is not None
        self.plot.setVisible(visible)
        self.view.set_row_visible(visible)
        self._refresh_plot()

    def _refresh_plot(self) -> None:
        result = self._result
        if (
            result is None
            or isinstance(result, CellCountResult)
            or not self.plot.isVisibleTo(self)
        ):
            return
        row = result.signal_row(self.view.row_position())
        top = 255.0 if result.signal.dtype == "uint8" else float(result.signal.max())
        self.plot.set_profile(row, result.threshold, top)

    def _align_plot(self) -> None:
        self.plot.set_extent(*self.view.extent())

    def _choose_color(self) -> None:
        color = QColorDialog.getColor(self._color, self, "Outline colour")
        if color.isValid():
            self._set_color(color)

    def _set_color(self, color: QColor) -> None:
        self._color = color
        swatch = QPixmap(14, 14)
        swatch.fill(color)
        self.color_button.setIcon(QIcon(swatch))
        self._refresh_outline()


class ResultPanel(QWidget):
    """The numbers for the current image."""

    add_clicked = Signal()

    def __init__(self) -> None:
        """Create an empty panel."""
        super().__init__()
        self._grid = QGridLayout()
        self._grid.setColumnStretch(1, 1)
        self._note = QLabel()
        self._note.setWordWrap(True)
        self.add = QPushButton("Add to report")
        self.add.clicked.connect(self.add_clicked)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addLayout(self._grid)
        layout.addWidget(self._note)
        layout.addWidget(self.add)
        self.show_note("")

    def show_summary(self, summary: Sequence[tuple[str, str]]) -> None:
        """Show labelled values, the first one larger than the others."""
        self.show_note("")
        for row, (label, value) in enumerate(summary):
            value_label = QLabel(value)
            value_label.setAlignment(Qt.AlignmentFlag.AlignRight)
            value_label.setTextInteractionFlags(
                Qt.TextInteractionFlag.TextSelectableByMouse
            )
            if row == 0:
                value_label.setObjectName("value")
            self._grid.addWidget(QLabel(label), row, 0)
            self._grid.addWidget(value_label, row, 1)
        self.add.setEnabled(True)

    def show_note(self, text: str, *, error: bool = False) -> None:
        """Replace the values with a text."""
        while (item := self._grid.takeAt(0)) is not None:
            if (widget := item.widget()) is not None:
                widget.hide()
                widget.deleteLater()
        self.add.setEnabled(False)
        self.set_hint(text, error=error)

    def set_hint(self, text: str, *, error: bool = False) -> None:
        """Show a text below the values."""
        self._note.setObjectName("error" if error else "")
        self._note.style().unpolish(self._note)  # apply the new object name
        self._note.style().polish(self._note)
        self._note.setText(text)
        self._note.setVisible(bool(text))

    def text(self) -> str:
        """Return everything the panel says."""
        words = []
        for index in range(self._grid.count()):
            item = self._grid.itemAt(index)
            widget = None if item is None else item.widget()
            if isinstance(widget, QLabel):
                words.append(widget.text())
        return " ".join([*words, self._note.text()]).strip()


class ReportModel(QAbstractTableModel):
    """Presents a report to a table view."""

    def __init__(self) -> None:
        """Create a model of an empty report."""
        super().__init__()
        self._report = Report()
        self._rows: list[dict[str, Any]] = []
        self._columns: list[str] = []
        self.unsaved = False

    def add(self, path: Path, params: object, result: AnyResult) -> bool:
        """Add a result unless it is already there. Return whether it was added."""
        added = self._report.add(path, params, result.measurements())
        if added:
            self._reload()
            self.unsaved = True
        return added

    def clear(self) -> None:
        """Remove all rows."""
        self._report.clear()
        self._reload()
        self.unsaved = False

    def save_csv(self, path: Path, style: Any) -> None:
        """Save the report."""
        self._report.save_csv(path, style)
        self.unsaved = False

    def _reload(self) -> None:
        self.beginResetModel()
        self._rows = self._report.rows
        self._columns = self._report.columns
        self.endResetModel()

    def rowCount(
        self, parent: QModelIndex | QPersistentModelIndex | None = None
    ) -> int:
        """Return the number of results."""
        return 0 if parent is not None and parent.isValid() else len(self._rows)

    def columnCount(
        self, parent: QModelIndex | QPersistentModelIndex | None = None
    ) -> int:
        """Return the number of columns."""
        return 0 if parent is not None and parent.isValid() else len(self._columns)

    def data(
        self,
        index: QModelIndex | QPersistentModelIndex,
        role: int = Qt.ItemDataRole.DisplayRole,
    ) -> Any:
        """Return the text of a cell. Files are shown without their folder."""
        column = self._columns[index.column()]
        value = self._rows[index.row()].get(column)
        if role == Qt.ItemDataRole.DisplayRole:
            return Path(str(value)).name if column == "file" else format_value(value)
        if role == Qt.ItemDataRole.ToolTipRole and column == "file":
            return value
        if role == Qt.ItemDataRole.TextAlignmentRole and isinstance(value, int | float):
            return Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter
        return None

    def headerData(
        self,
        section: int,
        orientation: Qt.Orientation,
        role: int = Qt.ItemDataRole.DisplayRole,
    ) -> Any:
        """Return column names and row numbers."""
        if role != Qt.ItemDataRole.DisplayRole:
            return None
        if orientation == Qt.Orientation.Horizontal:
            # While models are swapped, the view may ask for a column it had before.
            return self._columns[section] if section < len(self._columns) else None
        return section + 1


class ReportPanel(QWidget):
    """The report and what can be done with it."""

    export_clicked = Signal()
    clear_clicked = Signal()

    def __init__(self) -> None:
        """Create a panel without a report."""
        super().__init__()
        self.image_folder: Path | None = None
        self.table = QTableView()
        self.table.setSelectionBehavior(QTableView.SelectionBehavior.SelectRows)
        self.save_images = QCheckBox("Save outlined images")
        self.save_images.setToolTip(
            "Saves a copy with outlines of every image added to the report"
        )
        self.save_images.clicked.connect(self._choose_folder)
        self._title = QLabel()
        self.export = QPushButton("Export CSV…")
        self.export.clicked.connect(self.export_clicked)
        self.clear = QPushButton("Clear")
        self.clear.clicked.connect(self.clear_clicked)
        bar = QHBoxLayout()
        bar.addWidget(self._title)
        bar.addStretch()
        for widget in (self.save_images, self.clear, self.export):
            bar.addWidget(widget)
        layout = QVBoxLayout(self)
        layout.addLayout(bar)
        layout.addWidget(self.table)

    def set_model(self, title: str, model: ReportModel) -> None:
        """Show the report of an assay."""
        self._name = title
        self.table.setModel(model)
        self.refresh()

    def refresh(self) -> None:
        """Update everything that depends on the number of rows."""
        rows = self.table.model().rowCount()
        self._title.setText(
            f"{self._name} report: {rows} row{'' if rows == 1 else 's'}"
        )
        self.export.setEnabled(rows > 0)
        self.clear.setEnabled(rows > 0)
        self.table.resizeColumnsToContents()
        self.table.scrollToBottom()

    def _choose_folder(self, checked: bool) -> None:
        self.image_folder = None
        if checked:
            chosen = QFileDialog.getExistingDirectory(
                self, "Folder for outlined images"
            )
            self.image_folder = Path(chosen) if chosen else None
        self.save_images.setChecked(self.image_folder is not None)
        folder = "" if self.image_folder is None else f" to {self.image_folder.name}"
        self.save_images.setText(f"Save outlined images{folder}")
