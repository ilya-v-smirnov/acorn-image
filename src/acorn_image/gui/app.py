"""Starting the desktop program."""

import sys
from importlib.metadata import version
from pathlib import Path

from PySide6.QtCore import QLocale, QSettings
from PySide6.QtGui import QIcon
from PySide6.QtWidgets import QApplication

from acorn_image.gui.main_window import MainWindow
from acorn_image.gui.theme import apply_theme

RESOURCES = Path(__file__).parent / "resources"


def set_up(app: QApplication) -> None:
    """Give the application its name, icon, number format and look."""
    app.setApplicationName("Acorn Image")
    app.setOrganizationName("Acorn Image")
    app.setApplicationVersion(version("acorn-image"))
    app.setWindowIcon(QIcon(str(RESOURCES / "acorn.png")))
    locale = QLocale(QLocale.Language.English, QLocale.Country.UnitedKingdom)
    locale.setNumberOptions(QLocale.NumberOption.OmitGroupSeparator)
    QLocale.setDefault(locale)
    apply_theme(app)


def main() -> None:
    """Open the main window, with the folder named on the command line if any."""
    app = QApplication(sys.argv)
    set_up(app)
    window = MainWindow(QSettings())
    if len(sys.argv) > 1:
        window.open_folder(Path(sys.argv[1]))
    else:
        window.reopen_last_folder()
    window.show()
    sys.exit(app.exec())
