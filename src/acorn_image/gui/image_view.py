"""Showing an image, the outline on top of it and the signal along one row."""

from typing import Any

import numpy as np
from numpy.typing import NDArray
from PySide6.QtCore import QPointF, QRectF, QSize, Qt, Signal
from PySide6.QtGui import (
    QColor,
    QImage,
    QMouseEvent,
    QPainter,
    QPainterPath,
    QPaintEvent,
    QPen,
    QPixmap,
    QPolygonF,
    QResizeEvent,
    QWheelEvent,
)
from PySide6.QtWidgets import (
    QFrame,
    QGraphicsItem,
    QGraphicsLineItem,
    QGraphicsPixmapItem,
    QGraphicsScene,
    QGraphicsView,
    QWidget,
)

_BACKGROUND = QColor("#26241f")
_ROW_COLOR = QColor("#ffb43a")
_MAX_ZOOM = 40.0


def to_pixmap(pixels: NDArray[np.uint8]) -> QPixmap:
    """Convert gray, RGB or RGBA pixels to a pixmap."""
    formats = {
        1: QImage.Format.Format_Grayscale8,
        3: QImage.Format.Format_RGB888,
        4: QImage.Format.Format_RGBA8888,
    }
    channels = 1 if pixels.ndim == 2 else pixels.shape[2]
    height, width = pixels.shape[:2]
    data = np.ascontiguousarray(pixels)
    image = QImage(data.data, width, height, width * channels, formats[channels])
    return QPixmap.fromImage(image)


class ImageView(QGraphicsView):
    """An image that can be zoomed with the wheel and moved with the mouse."""

    row_moved = Signal(float)
    """The marked row moved. Carries its position in percent of the height."""

    extent_changed = Signal()
    """The image was zoomed or moved."""

    def __init__(self) -> None:
        """Create an empty view."""
        super().__init__()
        self._scene = QGraphicsScene(self)
        self.setScene(self._scene)
        self._image = QGraphicsPixmapItem()
        self._outline = QGraphicsPixmapItem()
        self._row = _RowMarker(self.row_moved)
        for item in (self._image, self._outline, self._row):
            self._scene.addItem(item)
        self._image.setTransformationMode(Qt.TransformationMode.SmoothTransformation)
        self._outline.setTransformationMode(Qt.TransformationMode.SmoothTransformation)
        self._row.hide()
        self._message = ""
        self._fitted = True
        self.setFrameShape(QFrame.Shape.NoFrame)
        self.setBackgroundBrush(_BACKGROUND)
        self.setDragMode(QGraphicsView.DragMode.ScrollHandDrag)
        self.setTransformationAnchor(QGraphicsView.ViewportAnchor.AnchorUnderMouse)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.setMinimumSize(320, 240)
        self.horizontalScrollBar().valueChanged.connect(self.extent_changed)

    def show_pixels(self, pixels: NDArray[np.uint8]) -> None:
        """Show an image. The zoom is kept if its size is the same as before."""
        pixmap = to_pixmap(pixels)
        resized = pixmap.size() != self._image.pixmap().size()
        self._message = ""
        self._image.setPixmap(pixmap)
        if resized:
            self._scene.setSceneRect(QRectF(pixmap.rect()))
            self._row.set_bounds(pixmap.size())
            self.fit()
        self.viewport().update()

    def show_message(self, text: str) -> None:
        """Show a text in place of the image."""
        self._image.setPixmap(QPixmap())
        self.set_outline(None)
        self.set_row_visible(False)
        self._message = text
        self.viewport().update()

    def set_outline(
        self, mask: NDArray[np.bool_] | None, color: QColor | None = None
    ) -> None:
        """Draw the marked pixels over the image, or remove the outline."""
        if mask is None or color is None:
            self._outline.setPixmap(QPixmap())
            return
        overlay = np.zeros((*mask.shape, 4), dtype=np.uint8)
        overlay[mask] = (color.red(), color.green(), color.blue(), 255)
        self._outline.setPixmap(to_pixmap(overlay))

    def has_outline(self) -> bool:
        """Return whether an outline is shown."""
        return not self._outline.pixmap().isNull()

    def set_row_visible(self, visible: bool) -> None:
        """Show or hide the marked row."""
        self._row.setVisible(visible)

    def row_position(self) -> float:
        """Return the position of the marked row in percent of the height."""
        return self._row.position()

    def move_row(self, position_pct: float) -> None:
        """Move the marked row."""
        self._row.move_to(position_pct)

    def extent(self) -> tuple[int, int]:
        """Return where the left and right image edges are in the view."""
        edges = self.mapFromScene(self._image.boundingRect()).boundingRect()
        return edges.left(), edges.right()

    def zoom(self) -> float:
        """Return the size of an image pixel on the screen."""
        return self.transform().m11()

    def fit(self) -> None:
        """Show the whole image and keep it fitted when the window is resized."""
        self._fitted = True
        if not self._image.pixmap().isNull():
            self.fitInView(self._image, Qt.AspectRatioMode.KeepAspectRatio)
        self.extent_changed.emit()

    def show_actual_size(self) -> None:
        """Show one image pixel as one screen pixel."""
        self._fitted = False
        self.resetTransform()
        self.extent_changed.emit()

    def wheelEvent(self, event: QWheelEvent) -> None:
        """Zoom around the mouse pointer."""
        factor = 1.0015 ** event.angleDelta().y()
        if (
            not self._image.pixmap().isNull()
            and 0.02 < self.zoom() * factor < _MAX_ZOOM
        ):
            self._fitted = False
            self.scale(factor, factor)
            self.extent_changed.emit()
        event.accept()

    def mouseDoubleClickEvent(self, event: QMouseEvent) -> None:
        """Show the whole image again."""
        self.fit()
        event.accept()

    def resizeEvent(self, event: QResizeEvent) -> None:
        """Keep the whole image visible unless the user has zoomed."""
        super().resizeEvent(event)
        if self._fitted:
            self.fit()
        self.extent_changed.emit()

    def drawForeground(self, painter: QPainter, rect: QRectF | Any) -> None:
        """Draw the message, if there is one."""
        super().drawForeground(painter, rect)
        if self._message:
            painter.save()
            painter.resetTransform()
            painter.setPen(QColor("#cfc8ba"))
            area = self.viewport().rect().adjusted(40, 0, -40, 0)
            flags = Qt.AlignmentFlag.AlignCenter | Qt.TextFlag.TextWordWrap
            painter.drawText(area, flags, self._message)
            painter.restore()


class _RowMarker(QGraphicsLineItem):
    """A horizontal line across the image that can be dragged up and down."""

    def __init__(self, moved: Any) -> None:
        super().__init__()
        self._moved = moved
        self._size = QSize(1, 1)
        pen = QPen(_ROW_COLOR, 2)
        pen.setCosmetic(True)
        self.setPen(pen)
        self.setCursor(Qt.CursorShape.SizeVerCursor)
        self.setFlag(QGraphicsItem.GraphicsItemFlag.ItemIsMovable)
        self.setFlag(QGraphicsItem.GraphicsItemFlag.ItemSendsGeometryChanges)

    def set_bounds(self, size: QSize) -> None:
        position = self.position()
        self._size = size
        self.setLine(0, 0, size.width(), 0)
        self.move_to(position if self.y() else 50)

    def position(self) -> float:
        return 100 * self.y() / self._size.height()

    def move_to(self, position_pct: float) -> None:
        self.setPos(0, position_pct * self._size.height() / 100)

    def itemChange(self, change: QGraphicsItem.GraphicsItemChange, value: Any) -> Any:
        if change is QGraphicsItem.GraphicsItemChange.ItemPositionChange:
            return QPointF(0, min(max(value.y(), 0), self._size.height()))
        if change is QGraphicsItem.GraphicsItemChange.ItemPositionHasChanged:
            self._moved.emit(self.position())
        return super().itemChange(change, value)

    def boundingRect(self) -> QRectF:
        # Wider than the line, which would be hard to grab otherwise.
        margin = max(4.0, self._size.height() / 80)
        return QRectF(0, -margin, self._size.width(), 2 * margin)

    def shape(self) -> QPainterPath:
        path = QPainterPath()
        path.addRect(self.boundingRect())
        return path


class ProfilePlot(QWidget):
    """A plot of the signal along one image row and the threshold."""

    def __init__(self) -> None:
        """Create an empty plot."""
        super().__init__()
        self._values: NDArray[np.float64] = np.empty(0)
        self._threshold = 0.0
        self._top = 1.0
        self._extent = (0, 1)
        self.setFixedHeight(110)

    def set_profile(
        self, values: NDArray[np.generic], threshold: float, top: float
    ) -> None:
        """Plot ``values`` on a scale from 0 to ``top``."""
        self._values = values.astype(np.float64)
        self._threshold = threshold
        self._top = max(top, threshold, 1e-9) * 1.05
        self.update()

    def set_extent(self, left: int, right: int) -> None:
        """Line the plot up with the image above it."""
        self._extent = (left, right)
        self.update()

    def paintEvent(self, event: QPaintEvent) -> None:
        """Draw the plot."""
        painter = QPainter(self)
        painter.fillRect(self.rect(), self.palette().base())
        if self._values.size < 2:
            return
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        width, height = self.width(), self.height()
        x = np.linspace(*self._extent, self._values.size)
        y = height - self._values / self._top * height
        points = [QPointF(a, b) for a, b in zip(x.tolist(), y.tolist(), strict=True)]
        painter.setPen(QPen(self.palette().text().color(), 1))
        painter.drawPolyline(QPolygonF(points))
        level = height - self._threshold / self._top * height
        painter.setPen(QPen(QColor("#e0563f"), 1.5, Qt.PenStyle.DashLine))
        painter.drawLine(QPointF(0, level), QPointF(width, level))
        label = QRectF(width - 90, 4, 84, 20)
        painter.fillRect(label, self.palette().base())
        painter.drawText(label, Qt.AlignmentFlag.AlignRight, "Threshold")
