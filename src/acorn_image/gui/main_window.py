"""The main window, which connects the panels to the analyses."""

from collections.abc import Sequence
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from PySide6.QtCore import QSettings, Qt
from PySide6.QtGui import QAction, QActionGroup, QCloseEvent, QKeySequence
from PySide6.QtWidgets import (
    QApplication,
    QFileDialog,
    QGroupBox,
    QHBoxLayout,
    QMainWindow,
    QMessageBox,
    QProgressBar,
    QPushButton,
    QScrollArea,
    QSplitter,
    QStackedWidget,
    QToolBar,
    QVBoxLayout,
    QWidget,
)

from acorn_image.core import (
    CsvStyle,
    ImageLoadError,
    find_images,
    load_image,
)
from acorn_image.gui.assays import ASSAYS, Assay
from acorn_image.gui.panels import (
    FilePanel,
    Mark,
    ReportModel,
    ReportPanel,
    ResultPanel,
    ViewPanel,
)
from acorn_image.gui.settings_form import SettingsForm
from acorn_image.gui.worker import AnalysisThread, Outcome, Outline

_WELCOME = "Open a folder with microscopy images to begin."
_CSV_STYLES = {
    "CSV with decimal point (*.csv)": CsvStyle.INTERNATIONAL,
    "CSV for Excel with decimal comma (*.csv)": CsvStyle.EUROPEAN,
}


@dataclass
class Session:
    """The work done with one assay.

    Attributes:
        assay: The assay.
        form: Its settings.
        report: Its report.
        marks: How the analysis of each image went.
    """

    assay: Assay
    form: SettingsForm[Any]
    report: ReportModel = field(default_factory=ReportModel)
    marks: dict[Path, Mark] = field(default_factory=dict)


@dataclass
class Tally:
    """Counts for the message at the end of a batch."""

    total: int
    done: int = 0
    added: int = 0
    failed: int = 0
    doubtful: int = 0
    not_saved: int = 0

    def message(self) -> str:
        """Describe the batch."""
        images = "1 image" if self.total == 1 else f"{self.total} images"
        done = images if self.done == self.total else f"{self.done} of {images}"
        parts = [f"{self.added} added to the report"]
        repeated = self.done - self.failed - self.added
        if repeated:
            parts.append(f"{repeated} already there")
        if self.failed:
            parts.append(f"{self.failed} failed")
        if self.doubtful:
            parts.append(f"{self.doubtful} to check")
        if self.not_saved:
            parts.append(f"{self.not_saved} outlined images could not be saved")
        return f"Analysed {done}: {', '.join(parts)}."


class MainWindow(QMainWindow):
    """Images on the left, settings and results on the right, report below."""

    def __init__(self, settings: QSettings) -> None:
        """Create the window. ``settings`` remembers the folder and the layout."""
        super().__init__()
        self._settings = settings
        self._folder: Path | None = None
        self._outcome: Outcome | None = None
        self._thread: AnalysisThread | None = None
        self._analysed_session: Session | None = None
        self._batch: Tally | None = None
        self._repeat = False
        self.sessions = [
            Session(assay, SettingsForm(assay.params_type, assay.sections))
            for assay in ASSAYS
        ]
        self.session = self.sessions[0]

        self.files = FilePanel()
        self.view = ViewPanel()
        self.result = ResultPanel()
        self.report = ReportPanel()
        self._build()
        self._connect()
        self.choose_assay(0)
        self.view.show_message(_WELCOME)
        self._restore_layout()

    # Building the window

    def _build(self) -> None:
        self.setWindowTitle("Acorn Image")
        self._tools = QToolBar("Assays")
        self._tools.setMovable(False)
        self._tools.toggleViewAction().setVisible(False)
        self.addToolBar(self._tools)
        self._assay_group = QActionGroup(self)
        for index, assay in enumerate(ASSAYS):
            action = self._assay_group.addAction(assay.title)
            action.setCheckable(True)
            action.setData(index)
            action.setShortcut(QKeySequence(f"Ctrl+{index + 1}"))
        self._tools.addActions(self._assay_group.actions())

        self.forms = QStackedWidget()
        for session in self.sessions:
            scroll = QScrollArea()
            scroll.setWidgetResizable(True)
            scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
            scroll.setWidget(session.form)
            self.forms.addWidget(scroll)
        self._reset = QPushButton("Restore defaults")
        self._analyse = QPushButton("Analyse image")
        self._analyse.setObjectName("primary")
        self._analyse_all = QPushButton("Analyse all")
        self._stop = QPushButton("Stop")
        self._stop.hide()
        buttons = QHBoxLayout()
        buttons.addWidget(self._analyse, 2)
        buttons.addWidget(self._analyse_all, 1)
        buttons.addWidget(self._stop, 1)
        result_group = QGroupBox("Result")
        result_layout = QVBoxLayout(result_group)
        result_layout.setContentsMargins(0, 6, 0, 0)
        result_layout.addWidget(self.result)
        self._side = QWidget()
        side = QVBoxLayout(self._side)
        side.addWidget(self.forms, 1)
        side.addWidget(self._reset)
        side.addLayout(buttons)
        side.addWidget(result_group)

        self._top = QSplitter(Qt.Orientation.Horizontal)
        for panel in (self.files, self.view, self._side):
            self._top.addWidget(panel)
        self._top.setStretchFactor(1, 1)
        self._top.setSizes([220, 760, 320])
        self._main = QSplitter(Qt.Orientation.Vertical)
        self._main.addWidget(self._top)
        self._main.addWidget(self.report)
        self._main.setStretchFactor(0, 1)
        self._main.setSizes([640, 190])
        self._main.setChildrenCollapsible(False)
        self._top.setChildrenCollapsible(False)
        self.setCentralWidget(self._main)
        self.resize(1320, 880)

        self._progress = QProgressBar()
        self._progress.setMaximumWidth(260)
        self._progress.hide()
        self.statusBar().addPermanentWidget(self._progress)
        self._build_menu()

    def _build_menu(self) -> None:
        file_menu = self.menuBar().addMenu("&File")
        open_action = file_menu.addAction("&Open folder…", self._ask_for_folder)
        open_action.setShortcut(QKeySequence.StandardKey.Open)
        export = file_menu.addAction("&Export report…", self.export_report)
        export.setShortcut(QKeySequence.StandardKey.Save)
        file_menu.addSeparator()
        file_menu.addAction("E&xit", self.close)
        analysis = self.menuBar().addMenu("&Analysis")
        self._analyse_action = QAction("&Analyse image", self)
        self._analyse_action.setShortcut("F5")
        self._analyse_all_action = QAction("Analyse a&ll images", self)
        self._analyse_all_action.setShortcut("Ctrl+F5")
        analysis.addActions([self._analyse_action, self._analyse_all_action])
        analysis.addSeparator()
        analysis.addActions(self._assay_group.actions())
        help_menu = self.menuBar().addMenu("&Help")
        help_menu.addAction("&About Acorn Image", self._show_about)

    def _connect(self) -> None:
        self._assay_group.triggered.connect(
            lambda action: self.choose_assay(action.data())
        )
        self.files.open_clicked.connect(self._ask_for_folder)
        self.files.recursive_toggled.connect(self._reload_folder)
        self.files.current_changed.connect(self._show_current)
        for session in self.sessions:
            session.form.changed.connect(self._check_outdated)
        self._reset.clicked.connect(lambda: self.session.form.reset())
        for trigger in (self._analyse.clicked, self._analyse_action.triggered):
            trigger.connect(self.analyse)
        for trigger in (self._analyse_all.clicked, self._analyse_all_action.triggered):
            trigger.connect(self.analyse_all)
        self._stop.clicked.connect(self._request_stop)
        self.result.add_clicked.connect(self.add_to_report)
        self.report.export_clicked.connect(self.export_report)
        self.report.clear_clicked.connect(self.clear_report)

    @property
    def busy(self) -> bool:
        """Whether an analysis is running."""
        return self._thread is not None

    # Choosing what to analyse

    def choose_assay(self, index: int) -> None:
        """Switch to another assay. Each one keeps its settings and report."""
        self.session = self.sessions[index]
        self._assay_group.actions()[index].setChecked(True)
        self.forms.setCurrentIndex(index)
        self.view.set_assay(self.session.assay)
        self.report.set_model(self.session.assay.title, self.session.report)
        self._show_marks()
        self._show_current()

    def open_folder(self, folder: Path) -> None:
        """Show the images in a folder."""
        try:
            paths = find_images(folder, self.files.recursive.isChecked())
        except OSError as error:
            self._warn("Cannot open the folder", str(error))
            return
        self._folder = folder
        for session in self.sessions:
            session.marks.clear()
        self._settings.setValue("folder", str(folder))
        self.setWindowTitle(f"{folder.name or folder} — Acorn Image")
        self.files.set_images(folder, paths)

    def reopen_last_folder(self) -> None:
        """Open the folder used last time, if it still exists."""
        folder = self._settings.value("folder")
        if isinstance(folder, str) and Path(folder).is_dir():
            self.open_folder(Path(folder))

    def _ask_for_folder(self) -> None:
        if self._batch is not None:
            return
        chosen = QFileDialog.getExistingDirectory(
            self, "Open folder with images", str(self._folder or "")
        )
        if chosen:
            self.open_folder(Path(chosen))

    def _reload_folder(self) -> None:
        if self._folder is not None:
            self.open_folder(self._folder)

    def _show_current(self) -> None:
        self._outcome = None
        self.result.show_note("")
        path = self.files.current()
        if path is None:
            self.view.show_message(
                _WELCOME if self._folder is None else "There are no images here."
            )
        else:
            try:
                self.view.set_image(load_image(path))
            except ImageLoadError as error:
                self.view.show_message(str(error))
            else:
                self.result.show_note("Not analysed yet.")
                # Bring back the result of an image that was analysed before.
                if path in self.session.marks:
                    self.analyse()
        self._update_controls()

    def _show_marks(self) -> None:
        self.files.set_marks(self.session.marks)

    # Analysing

    def analyse(self) -> None:
        """Analyse the selected image in the background."""
        path = self.files.current()
        if path is None or self._batch is not None:
            return
        if self._thread is not None:
            self._repeat = True
            return
        self.result.show_note("Analysing…")
        self._start([path], self._outline())

    def analyse_all(self) -> None:
        """Analyse every image and add the results to the report."""
        paths = self.files.paths()
        if not paths or self._thread is not None:
            return
        self._batch = Tally(len(paths))
        self._progress.setRange(0, len(paths))
        self._progress.setValue(0)
        self._start(paths, self._outline(self.report.image_folder))

    def _start(self, paths: Sequence[Path], outline: Outline) -> None:
        session = self._analysed_session = self.session
        thread = AnalysisThread(
            self, session.assay, paths, session.form.params(), outline
        )
        thread.ready.connect(self._receive)
        thread.finished.connect(self._finish)
        self._thread = thread
        self._update_controls()
        thread.start()

    def _receive(self, outcome: Outcome) -> None:
        item, session = outcome.item, self._analysed_session
        if session is None:
            return
        warning = None if item.result is None else session.assay.warning(item.result)
        mark = session.marks[item.path] = Mark(item.error, warning)
        if self._batch is not None:
            self._batch.doubtful += warning is not None
            self._count(self._batch, session, outcome)
            self.files.select_quietly(item.path)
        if session is self.session:
            self.files.mark(item.path, mark)
            if item.path == self.files.current():
                self._show_outcome(outcome)

    def _count(self, tally: Tally, session: Session, outcome: Outcome) -> None:
        item = outcome.item
        tally.done += 1
        tally.failed += item.result is None
        tally.not_saved += outcome.save_error is not None
        if item.result is not None:
            tally.added += session.report.add(item.path, outcome.params, item.result)
            self.report.refresh()
        self._progress.setValue(tally.done)
        self.statusBar().showMessage(f"Analysed {tally.done} of {tally.total}")

    def _show_outcome(self, outcome: Outcome) -> None:
        item = outcome.item
        if item.image is None:
            self.view.show_message(item.error or "")
        else:
            self.view.set_image(item.image, item.result)
        if item.result is None:
            self._outcome = None
            self.result.show_note(item.error or "", error=True)
        else:
            self._outcome = outcome
            self.result.show_summary(self.session.assay.summary(item.result))
            self._check_outdated()

    def _finish(self) -> None:
        if self._thread is not None:
            self._thread.wait()
            self._thread.deleteLater()
            self._thread = None
        if self._batch is not None:
            self.statusBar().showMessage(self._batch.message())
            self._batch = None
        self._update_controls()
        if self._repeat:
            self._repeat = False
            self.analyse()

    def _request_stop(self) -> None:
        if self._thread is not None:
            self._thread.requestInterruption()
            self._stop.setEnabled(False)

    def _check_outdated(self) -> None:
        if self._outcome is not None:
            outdated = self._outcome.params != self.session.form.params()
            if outdated:
                self.result.set_hint(
                    "The settings have changed. Analyse again to update the result."
                )
            else:
                warning = self.session.assay.warning(self._outcome.item.result)
                self.result.set_hint(warning or "", error=warning is not None)

    def _update_controls(self) -> None:
        in_batch = self._batch is not None
        ready = self.files.current() is not None and not in_batch
        self._analyse.setEnabled(ready)
        self._analyse_action.setEnabled(ready)
        self._analyse_all.setEnabled(ready and self._thread is None)
        self._analyse_all_action.setEnabled(ready and self._thread is None)
        for panel in (self.files, self.forms, self._reset, self.report):
            panel.setEnabled(not in_batch)
        self._assay_group.setEnabled(not in_batch)
        self.result.add.setEnabled(self._outcome is not None and not in_batch)
        self._analyse_all.setVisible(not in_batch)
        self._stop.setVisible(in_batch)
        self._stop.setEnabled(in_batch)
        self._progress.setVisible(in_batch)

    def _outline(self, folder: Path | None = None) -> Outline:
        return Outline(
            self.view.outline_width.value(), self.view.outline_color(), folder
        )

    # Reporting

    def add_to_report(self) -> None:
        """Add the current result to the report."""
        if self._outcome is None:
            return
        item = self._outcome.item
        if item.result is None or item.image is None:
            return
        if not self.session.report.add(item.path, self._outcome.params, item.result):
            self.statusBar().showMessage("This result is already in the report.")
            return
        self.report.refresh()
        self.statusBar().showMessage(f"{item.path.name} added to the report.")
        outline = self._outline(self.report.image_folder)
        try:
            outline.save(self.session.assay, item.path, item.image, item.result)
        except OSError as error:
            self._warn("Cannot save the outlined image", str(error))

    def export_report(self) -> None:
        """Ask for a file name and save the report."""
        report = self.session.report
        if report.rowCount() == 0:
            self.statusBar().showMessage("The report is empty.")
            return
        proposed = (self._folder or Path()) / f"{self.session.assay.suffix}_report.csv"
        name, style = QFileDialog.getSaveFileName(
            self, "Export report", str(proposed), ";;".join(_CSV_STYLES)
        )
        if not name:
            return
        path = Path(name)
        if not path.suffix:
            path = path.with_suffix(".csv")
        try:
            report.save_csv(path, _CSV_STYLES.get(style, CsvStyle.INTERNATIONAL))
        except OSError as error:
            self._warn("Cannot save the report", f"{error}\nIs it open in Excel?")
        else:
            self.statusBar().showMessage(f"Report saved to {path}")

    def clear_report(self) -> None:
        """Empty the report after asking."""
        report = self.session.report
        if not report.unsaved or self._confirm("Clear the report without saving it?"):
            report.clear()
            self.report.refresh()

    # Everything else

    def _confirm(self, question: str) -> bool:
        answer = QMessageBox.question(self, "Acorn Image", question)
        return answer == QMessageBox.StandardButton.Yes

    def _warn(self, title: str, text: str) -> None:
        QMessageBox.warning(self, title, text)

    def _show_about(self) -> None:
        QMessageBox.about(
            self,
            "About Acorn Image",
            f"<h3>Acorn Image {QApplication.applicationVersion()}</h3>"
            "<p>Wound healing, confluence and cell counting measurements "
            "for microscopy images.</p>"
            "<p>© 2019-2026 Ilya V. Smirnov. MIT licence.</p>",
        )

    def _restore_layout(self) -> None:
        for name, restore in (
            ("geometry", self.restoreGeometry),
            ("columns", self._top.restoreState),
            ("rows", self._main.restoreState),
        ):
            state = self._settings.value(name)
            if state is not None:
                restore(state)

    def closeEvent(self, event: QCloseEvent) -> None:
        """Ask about unsaved reports, then stop the analysis and close."""
        unsaved = [s.assay.title for s in self.sessions if s.report.unsaved]
        if unsaved and not self._confirm(
            f"Close without saving the report: {', '.join(unsaved)}?"
        ):
            event.ignore()
            return
        if self._thread is not None:
            self._repeat = False
            self._thread.requestInterruption()
            self._thread.wait()
        self._settings.setValue("geometry", self.saveGeometry())
        self._settings.setValue("columns", self._top.saveState())
        self._settings.setValue("rows", self._main.saveState())
        event.accept()
