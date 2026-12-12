"""Colours and style sheet. Follows the light or dark setting of the system."""

from PySide6.QtGui import QColor, QPalette
from PySide6.QtWidgets import QApplication

ACCENT = "#a8640f"
ERROR = "#d1443a"

_STYLE = f"""
QToolBar {{ border: none; padding: 6px; spacing: 4px; }}
QToolBar QToolButton {{ padding: 6px 14px; border-radius: 4px; }}
QToolBar QToolButton:hover {{ background: palette(midlight); }}
QToolBar QToolButton:checked {{ background: {ACCENT}; color: white; }}
QPushButton {{ padding: 5px 14px; }}
QPushButton#primary {{
    background: {ACCENT}; color: white; border: none; border-radius: 4px;
    padding: 8px 14px; font-weight: 600;
}}
QPushButton#primary:hover {{ background: #8f540b; }}
QPushButton#primary:disabled {{ background: palette(mid); color: palette(midlight); }}
QGroupBox {{ font-weight: 600; border: none; margin-top: 22px; }}
QGroupBox::title {{ subcontrol-origin: margin; left: 0; top: 4px; }}
QLabel#value {{ font-size: 15pt; font-weight: 600; }}
QLabel#error {{ color: {ERROR}; }}
QScrollArea {{ border: none; }}
"""


def apply_theme(app: QApplication) -> None:
    """Use the Fusion style, which looks the same on every system."""
    app.setStyle("Fusion")
    _apply_colors(app)
    app.styleHints().colorSchemeChanged.connect(lambda: _apply_colors(app))


def _apply_colors(app: QApplication) -> None:
    # Only these colours are fixed, the rest come from the system.
    palette = QPalette()
    palette.setColor(QPalette.ColorRole.Highlight, QColor(ACCENT))
    palette.setColor(QPalette.ColorRole.HighlightedText, QColor("white"))
    palette.setColor(QPalette.ColorRole.Accent, QColor(ACCENT))
    # While a style sheet is set, widgets keep the colours they had before.
    app.setStyleSheet("")
    app.setPalette(palette)
    app.setStyleSheet(_STYLE)
