"""The main window, used the way a person would use it."""

import csv
import time

import numpy as np
import pytest
from PIL import Image as PILImage
from PySide6.QtCore import QPoint, QPointF, QSettings, Qt
from PySide6.QtGui import QWheelEvent
from PySide6.QtWidgets import QApplication, QFileDialog, QMessageBox
from samples import culture

from acorn_image.core import Channel, Correction, Threshold, WoundParams
from acorn_image.gui.app import set_up
from acorn_image.gui.assays import ASSAYS
from acorn_image.gui.main_window import MainWindow
from acorn_image.gui.settings_form import SettingsForm

WOUND, CONFLUENCE, CELLS = range(3)


@pytest.fixture(scope="session")
def qapp_args():
    return ["acorn-image"]


@pytest.fixture
def window(qtbot, qapp, tmp_path):
    return new_window(qtbot, tmp_path)


def new_window(qtbot, tmp_path):
    settings = QSettings(str(tmp_path / "s.ini"), QSettings.Format.IniFormat)
    window = MainWindow(settings)
    qtbot.addWidget(window, before_close_func=forget_reports)
    window.show()
    return window


def forget_reports(window):
    """Let the window close without asking about unsaved reports."""
    for session in window.sessions:
        session.report.unsaved = False


@pytest.fixture
def folder(tmp_path):
    folder = tmp_path / "images"
    folder.mkdir()
    for number, gap in enumerate((40, 60, 80), start=1):
        save_scratch(folder / f"{number}.png", gap)
    return folder


def save_scratch(path, gap=40):
    pixels = np.random.default_rng(0).integers(60, 200, (120, 160), dtype=np.uint8)
    pixels[:, 40 : 40 + gap] = 128
    PILImage.fromarray(pixels).save(path)


def wait(qtbot, window):
    qtbot.waitUntil(lambda: window._thread is None, timeout=20_000)


def rows(window):
    return window.session.report.rowCount()


def answer(monkeypatch, button):
    asked = []
    monkeypatch.setattr(
        QMessageBox, "question", lambda *args: asked.append(args[2]) or button
    )
    return asked


# Analysing


@pytest.mark.parametrize("index", [WOUND, CONFLUENCE, CELLS])
def test_analyse_one_image(qtbot, window, folder, index):
    window.choose_assay(index)
    if index == CELLS:
        window.session.form.editor("seed_threshold").setCurrentText("Otsu")
    window.open_folder(folder)
    assert "Not analysed" in window.result.text()
    assert not window.result.add.isEnabled()

    window._analyse.click()
    wait(qtbot, window)

    label = ["Wound area", "Confluence", "Cells"][index]
    assert window.result.text().startswith(label)
    assert window.view.view.has_outline()
    assert rows(window) == 0
    window.result.add.click()
    window.result.add.click()
    assert rows(window) == 1


def test_analyse_all_skips_the_damaged_file(qtbot, window, folder):
    (folder / "0.jpg").write_text("not an image")
    window.open_folder(folder)

    window._analyse_all.click()
    assert not window.files.isEnabled()
    assert window._stop.isVisible()
    wait(qtbot, window)

    assert rows(window) == 3
    assert window.statusBar().currentMessage() == (
        "Analysed 4 images: 3 added to the report, 1 failed."
    )
    assert "0.jpg" in window.files.list.item(0).toolTip()
    assert not window.files.list.item(1).icon().isNull()
    assert window.files.isEnabled()
    assert window.files.current() == folder / "3.png"


def test_analyse_all_works_with_a_single_image(qtbot, window, tmp_path):
    save_scratch(tmp_path / "only.png")
    window.open_folder(tmp_path)

    window.analyse_all()
    wait(qtbot, window)

    assert rows(window) == 1


def test_analyse_all_works_with_subfolders(qtbot, window, folder):
    (folder / "day 2").mkdir()
    save_scratch(folder / "day 2" / "1.png")
    window.open_folder(folder)
    window.files.recursive.click()
    assert len(window.files.paths()) == 4

    window.analyse_all()
    wait(qtbot, window)

    assert rows(window) == 4


def test_batch_can_be_stopped(qtbot, window, folder):
    for number in range(4, 30):
        save_scratch(folder / f"{number}.png")
    window.open_folder(folder)

    window.analyse_all()
    qtbot.waitUntil(lambda: rows(window) >= 1, timeout=20_000)
    window._stop.click()
    wait(qtbot, window)

    assert 1 <= rows(window) < 29
    assert "of 29 images" in window.statusBar().currentMessage()
    assert window._analyse_all.isEnabled()


def test_analysed_image_shows_its_result_when_selected_again(qtbot, window, folder):
    window.open_folder(folder)
    window.analyse()
    wait(qtbot, window)

    window.files.list.setCurrentRow(1)
    assert "Not analysed" in window.result.text()
    assert not window.view.view.has_outline()
    window.files.list.setCurrentRow(0)
    wait(qtbot, window)

    assert "Wound area" in window.result.text()


def test_result_never_appears_on_another_image(qtbot, window, folder):
    window.open_folder(folder)
    window.analyse()

    window.files.list.setCurrentRow(1)
    wait(qtbot, window)

    assert "Not analysed" in window.result.text()
    assert not window.view.view.has_outline()


def test_request_during_an_analysis_is_carried_out_afterwards(qtbot, window, folder):
    window.open_folder(folder)
    window.analyse()
    window.files.list.setCurrentRow(1)
    window.analyse()

    qtbot.waitUntil(lambda: "Wound area" in window.result.text(), timeout=20_000)

    assert window._outcome.item.path == folder / "2.png"


def test_failed_analysis_is_explained_and_can_be_corrected(qtbot, window, tmp_path):
    ramp = np.tile(np.arange(256, dtype=np.uint8), (50, 1))
    PILImage.fromarray(ramp).save(tmp_path / "ramp.png")
    window.choose_assay(CELLS)
    window.open_folder(tmp_path)

    window.analyse()
    wait(qtbot, window)
    assert "Choose Otsu or Mean" in window.result.text()
    assert not window.result.add.isEnabled()

    window.session.form.editor("seed_threshold").setCurrentText("Otsu")
    window.analyse()
    wait(qtbot, window)
    assert window.result.text().startswith("Cells")


def test_nearly_empty_image_is_pointed_out(qtbot, window, tmp_path):
    for name, cells in (("1 empty", 0), ("2 normal", 50)):
        PILImage.fromarray(culture(cells)[0].pixels).save(tmp_path / f"{name}.png")
    window.choose_assay(CONFLUENCE)
    window.open_folder(tmp_path)

    window.analyse_all()
    wait(qtbot, window)
    assert window.statusBar().currentMessage() == (
        "Analysed 2 images: 2 added to the report, 1 to check."
    )
    assert "far too high" not in window.result.text()
    assert "far too high" in window.files.list.item(0).toolTip()
    assert "far too high" not in window.files.list.item(1).toolTip()
    report = window.session.report
    assert [row["needs_check"] for row in report._rows] == [True, False]

    window.files.list.setCurrentRow(0)
    wait(qtbot, window)
    assert "far too high" in window.result.text()

    window.session.form.editor("offset_pct").setValue(1)
    assert "settings have changed" in window.result.text()
    window.analyse()
    wait(qtbot, window)
    assert window.result.text() == "Confluence 0.0 %"


def test_changed_settings_mark_the_result_as_outdated(qtbot, window, folder):
    window.open_folder(folder)
    window.analyse()
    wait(qtbot, window)
    editor = window.session.form.editor("smoothing_radius")

    editor.setValue(2)
    assert "settings have changed" in window.result.text()
    editor.setValue(6)
    assert "settings have changed" not in window.result.text()


def test_assays_keep_their_own_settings_and_reports(qtbot, window, folder):
    window.open_folder(folder)
    window.session.form.editor("smoothing_radius").setValue(4)
    window.analyse_all()
    wait(qtbot, window)

    window._assay_group.actions()[CONFLUENCE].trigger()
    assert rows(window) == 0
    assert window.session.form.editor("smoothing_radius").value() == 3
    window._assay_group.actions()[WOUND].trigger()
    wait(qtbot, window)

    assert rows(window) == 3
    assert window.session.form.editor("smoothing_radius").value() == 4


# Files


def test_empty_and_missing_folders(window, tmp_path, monkeypatch):
    warnings = []
    monkeypatch.setattr(QMessageBox, "warning", lambda *args: warnings.append(args))

    window.open_folder(tmp_path)
    window.analyse()
    window.analyse_all()
    assert not window._analyse.isEnabled()
    assert warnings == []
    window.open_folder(tmp_path / "missing")
    assert len(warnings) == 1


def test_last_folder_is_remembered(qtbot, window, folder, tmp_path):
    window.open_folder(folder)
    window.close()

    again = new_window(qtbot, tmp_path)
    again.reopen_last_folder()

    assert len(again.files.paths()) == 3


# Reports


@pytest.mark.parametrize(("style", "number"), [("point", "1.2"), ("comma", "1,2")])
def test_export(qtbot, window, folder, tmp_path, monkeypatch, style, number):
    window.open_folder(folder)
    window.analyse_all()
    wait(qtbot, window)

    def choose(parent, title, proposed, filters):
        assert proposed.endswith("wound_report.csv")
        chosen = next(name for name in filters.split(";;") if style in name)
        return str(tmp_path / "result"), chosen

    monkeypatch.setattr(QFileDialog, "getSaveFileName", choose)
    window.report.export.click()

    text = (tmp_path / "result.csv").read_text("utf-8-sig")
    delimiter = ";" if style == "comma" else ","
    table = list(csv.DictReader(text.splitlines(), delimiter=delimiter))
    assert len(table) == 3
    assert table[0]["contrast"] == number
    assert not window.session.report.unsaved


def test_outlined_images_are_saved(qtbot, window, folder, tmp_path, monkeypatch):
    target = tmp_path / "outlined"
    target.mkdir()
    monkeypatch.setattr(QFileDialog, "getExistingDirectory", lambda *args: str(target))
    window.open_folder(folder)
    window.report.save_images.click()

    window.analyse_all()
    wait(qtbot, window)

    saved = sorted(path.name for path in target.iterdir())
    assert saved == [f"{number}_wound_000.png" for number in (1, 2, 3)]
    with PILImage.open(target / saved[0]) as image:
        assert image.mode == "RGB"
        assert (np.asarray(image) == (255, 0, 0)).all(axis=2).any()


def test_lost_folder_for_outlined_images_is_reported(
    qtbot, window, folder, tmp_path, monkeypatch
):
    missing = str(tmp_path / "missing")
    monkeypatch.setattr(QFileDialog, "getExistingDirectory", lambda *args: missing)
    window.open_folder(folder)
    window.report.save_images.click()

    window.analyse_all()
    wait(qtbot, window)

    assert rows(window) == 3
    assert "3 outlined images could not be saved" in window.statusBar().currentMessage()


def test_cancelling_the_folder_choice_leaves_saving_off(window, monkeypatch):
    monkeypatch.setattr(QFileDialog, "getExistingDirectory", lambda *args: "")

    window.report.save_images.click()

    assert not window.report.save_images.isChecked()


def test_unsaved_report_is_not_lost_without_asking(qtbot, window, folder, monkeypatch):
    window.open_folder(folder)
    window.analyse_all()
    wait(qtbot, window)

    asked = answer(monkeypatch, QMessageBox.StandardButton.No)
    window.report.clear.click()
    assert not window.close()
    assert rows(window) == 3
    assert len(asked) == 2

    answer(monkeypatch, QMessageBox.StandardButton.Yes)
    window.report.clear.click()
    assert rows(window) == 0


def test_closing_during_a_batch(qtbot, window, folder, monkeypatch):
    answer(monkeypatch, QMessageBox.StandardButton.Yes)
    window.open_folder(folder)
    window.analyse_all()

    started = time.monotonic()
    assert window.close()
    assert time.monotonic() - started < 10


# The image


def test_view_layers_and_outline(qtbot, window, folder):
    window.open_folder(folder)
    assert not window.view.layer.isEnabled()
    window.analyse()
    wait(qtbot, window)

    for layer in (window.view.CORRECTED, window.view.DETECTED, window.view.ORIGINAL):
        window.view.layer.setCurrentText(layer)
        assert window.view.view.has_outline()
    window.view.outline.setChecked(False)
    assert not window.view.view.has_outline()


def test_profile_row_can_be_moved_to_both_edges(qtbot, window, folder):
    window.open_folder(folder)
    window.analyse()
    wait(qtbot, window)
    window.view.profile.setChecked(True)
    assert window.view.plot.isVisible()

    for position, expected in ((0, 0), (100, 100), (140, 100), (-5, 0)):
        window.view.view.move_row(position)
        assert window.view.view.row_position() == expected
        window.view.plot.grab()

    window.choose_assay(CELLS)
    assert not window.view.plot.isVisible()


def test_profile_row_can_be_dragged(qtbot, window, folder):
    window.open_folder(folder)
    window.analyse()
    wait(qtbot, window)
    window.view.profile.setChecked(True)
    view = window.view.view
    start = view.mapFromScene(80, 60)
    end = view.mapFromScene(20, 90)

    left = Qt.MouseButton.LeftButton
    qtbot.mousePress(view.viewport(), left, pos=start)
    qtbot.mouseMove(view.viewport(), end)
    qtbot.mouseRelease(view.viewport(), left, pos=end)

    assert view.row_position() == pytest.approx(75, abs=2)


def test_zoom_is_kept_between_images_of_the_same_size(window, folder):
    window.open_folder(folder)
    window.view.view.show_actual_size()

    window.files.list.setCurrentRow(1)

    assert window.view.view.zoom() == 1
    window.view.view.fit()
    assert window.view.view.zoom() != 1


# The settings form


@pytest.mark.parametrize("assay", ASSAYS, ids=lambda assay: assay.title)
def test_form_starts_with_the_default_settings(qtbot, assay):
    form = SettingsForm(assay.params_type, assay.sections)
    qtbot.addWidget(form)

    assert form.params() == assay.params_type()


def test_form_returns_what_it_was_given(qtbot):
    form = SettingsForm(ASSAYS[WOUND].params_type, ASSAYS[WOUND].sections)
    qtbot.addWidget(form)
    params = WoundParams(
        correction=Correction(channel=Channel.BLUE, brightness=2.5, invert=True),
        threshold=Threshold.OTSU,
        offset_pct=-3.5,
        pixel_size_um=0.65,
    )

    form.set_params(params)
    assert form.params() == params
    form.reset()
    assert form.params() == WoundParams()


def test_scrolling_over_the_form_does_not_change_settings(qtbot):
    form = SettingsForm(ASSAYS[WOUND].params_type, ASSAYS[WOUND].sections)
    qtbot.addWidget(form)
    editor = form.editor("smoothing_radius")
    event = QWheelEvent(
        QPointF(5, 5), QPointF(5, 5), QPoint(0, 0), QPoint(0, 120),
        Qt.MouseButton.NoButton, Qt.KeyboardModifier.NoModifier,
        Qt.ScrollPhase.NoScrollPhase, False,
    )  # fmt: skip

    QApplication.sendEvent(editor, event)

    assert form.params() == WoundParams()


def test_application_set_up(qapp):
    set_up(qapp)

    assert not qapp.windowIcon().isNull()
    assert qapp.applicationVersion()
