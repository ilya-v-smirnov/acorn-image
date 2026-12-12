"""A form that edits the settings of an assay."""

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, fields
from enum import StrEnum
from typing import Any

from PySide6.QtCore import QEvent, QObject, Qt, Signal
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDoubleSpinBox,
    QFormLayout,
    QGroupBox,
    QSpinBox,
    QVBoxLayout,
    QWidget,
)

from acorn_image.core import Correction
from acorn_image.core.report import flatten


@dataclass(frozen=True)
class Number:
    """A numeric setting. Without ``decimals`` it is a whole number."""

    label: str
    tip: str
    low: float
    high: float
    step: float = 1
    decimals: int = 0
    unit: str = ""
    optional: bool = False
    """Whether the lowest value means that the setting is not set."""


@dataclass(frozen=True)
class Choice:
    """A setting with a fixed list of values."""

    label: str
    tip: str
    options: type[StrEnum]


@dataclass(frozen=True)
class Flag:
    """A setting that is on or off."""

    label: str
    tip: str


type Field = Number | Choice | Flag
type Section = tuple[str, Mapping[str, Field]]


class SettingsForm[Params](QWidget):
    """Editors for every field of a settings dataclass.

    Names in ``sections`` refer to fields of the dataclass or of the
    ``Correction`` it contains.
    """

    changed = Signal()

    def __init__(self, params_type: type[Params], sections: Sequence[Section]) -> None:
        """Create the editors and fill them with the default settings."""
        super().__init__()
        self._params_type = params_type
        self._fields: dict[str, Field] = {}
        self._editors: dict[str, QWidget] = {}
        self._wheel_guard = _WheelGuard(self)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 10, 0)
        for title, section in sections:
            group = QGroupBox(title)
            form = QFormLayout(group)
            form.setContentsMargins(0, 6, 0, 0)
            form.setFieldGrowthPolicy(
                QFormLayout.FieldGrowthPolicy.AllNonFixedFieldsGrow
            )
            for name, field in section.items():
                self._add(form, name, field)
            layout.addWidget(group)
        layout.addStretch()
        self.reset()

    def params(self) -> Params:
        """Return the settings as they are in the form."""
        values: dict[str, Any] = {name: self._value(name) for name in self._editors}
        correction_names = {field.name for field in fields(Correction)}
        correction = {name: values.pop(name) for name in correction_names & set(values)}
        factory: Any = self._params_type
        params: Params = factory(correction=Correction(**correction), **values)
        return params

    def set_params(self, params: Params) -> None:
        """Show these settings in the form."""
        values = flatten(params)
        for name in self._editors:
            self._set_value(name, values[name])

    def reset(self) -> None:
        """Return to the default settings."""
        self.set_params(self._params_type())

    def editor(self, name: str) -> QWidget:
        """Return the widget that edits a setting."""
        return self._editors[name]

    def _add(self, form: QFormLayout, name: str, field: Field) -> None:
        editor: QWidget
        match field:
            case Number():
                editor = self._number_editor(field)
            case Choice():
                editor = QComboBox()
                for option in field.options:
                    editor.addItem(option.value, option)
                editor.currentIndexChanged.connect(self.changed)
            case Flag():
                editor = QCheckBox(field.label)
                editor.toggled.connect(self.changed)
        editor.setToolTip(field.tip)
        editor.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        editor.installEventFilter(self._wheel_guard)
        self._fields[name] = field
        self._editors[name] = editor
        if isinstance(field, Flag):
            form.addRow(editor)
        else:
            form.addRow(field.label, editor)
            form.labelForField(editor).setToolTip(field.tip)

    def _number_editor(self, field: Number) -> QWidget:
        editor: QSpinBox | QDoubleSpinBox
        if field.decimals:
            editor = QDoubleSpinBox()
            editor.setDecimals(field.decimals)
            editor.setRange(field.low, field.high)
            editor.setSingleStep(field.step)
        else:
            editor = QSpinBox()
            editor.setRange(int(field.low), int(field.high))
            editor.setSingleStep(int(field.step))
        if field.unit:
            editor.setSuffix(f" {field.unit}")
        if field.optional:
            editor.setSpecialValueText("Not set")
        # Wait until typing is finished before reporting a change.
        editor.setKeyboardTracking(False)
        editor.valueChanged.connect(self.changed)
        return editor

    def _value(self, name: str) -> object:
        field, editor = self._fields[name], self._editors[name]
        if isinstance(editor, QCheckBox):
            return editor.isChecked()
        if isinstance(editor, QComboBox):
            assert isinstance(field, Choice)
            return field.options(editor.currentData())
        assert isinstance(editor, QSpinBox | QDoubleSpinBox)
        assert isinstance(field, Number)
        if field.optional and editor.value() == editor.minimum():
            return None
        return editor.value()

    def _set_value(self, name: str, value: Any) -> None:
        editor = self._editors[name]
        if isinstance(editor, QCheckBox):
            editor.setChecked(value)
        elif isinstance(editor, QComboBox):
            editor.setCurrentText(value)
        elif isinstance(editor, QSpinBox):
            editor.setValue(editor.minimum() if value is None else int(value))
        elif isinstance(editor, QDoubleSpinBox):
            editor.setValue(editor.minimum() if value is None else value)


class _WheelGuard(QObject):
    """Stops scrolling over the form from changing the settings by accident."""

    def eventFilter(self, watched: QObject, event: QEvent) -> bool:
        """Pass wheel events of unfocused editors on to the scroll area."""
        if (
            event.type() == QEvent.Type.Wheel
            and isinstance(watched, QWidget)
            and not watched.hasFocus()
        ):
            event.ignore()
            return True
        return super().eventFilter(watched, event)
