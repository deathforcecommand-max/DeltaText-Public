"""Custom theme editing, import/export, presets, and default restoration."""

from PySide6.QtGui import QColor
from PySide6.QtWidgets import (QColorDialog, QComboBox, QDialog, QDialogButtonBox,
                               QFileDialog, QFormLayout, QHBoxLayout, QLabel,
                               QLineEdit, QMessageBox, QPushButton, QVBoxLayout)

from .themes import Theme, default_theme, presets


class ThemeDialog(QDialog):
    def __init__(self, theme, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Theme colors")
        self.resize(500, 310)
        self.theme = Theme(theme.name, dict(theme.colors))
        layout = QVBoxLayout(self)
        layout.addWidget(QLabel("Customize interface and syntax colors. Readability is checked before applying."))
        form = QFormLayout()
        self.name = QLineEdit(theme.name)
        form.addRow("Theme name", self.name)
        self.preset = QComboBox()
        self.preset.addItem("Choose a preset…")
        self.preset.addItems(list(presets()))
        self.preset.currentTextChanged.connect(self.choose_preset)
        form.addRow("Preset", self.preset)
        self.key = QComboBox()
        self.key.addItems(sorted(theme.colors))
        self.key.currentTextChanged.connect(self.update_swatch)
        form.addRow("Color to change", self.key)
        self.swatch = QPushButton()
        self.swatch.clicked.connect(self.choose_color)
        form.addRow("Current color", self.swatch)
        layout.addLayout(form)
        row = QHBoxLayout()
        for title, callback in (("Load theme…", self.load_theme), ("Save theme…", self.save_theme),
                                 ("Restore default", self.restore_default)):
            button = QPushButton(title)
            button.clicked.connect(callback)
            row.addWidget(button)
        layout.addLayout(row)
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)
        self.update_swatch()

    def update_swatch(self, *_):
        color = self.theme.colors[self.key.currentText()]
        self.swatch.setText(color + " — choose color")
        self.swatch.setStyleSheet(f"border: 3px solid {color}; padding: 6px;")

    def choose_preset(self, name):
        if name in presets():
            self.theme = presets()[name]
            self.name.setText(name)
            self.update_swatch()

    def choose_color(self):
        key = self.key.currentText()
        chosen = QColorDialog.getColor(QColor(self.theme.colors[key]), self, f"Choose {key} color")
        if chosen.isValid():
            colors = dict(self.theme.colors)
            colors[key] = chosen.name()
            candidate = Theme(self.name.text(), colors)
            try:
                candidate.validate()
            except ValueError as error:
                QMessageBox.warning(self, "Color needs more contrast", str(error))
                return
            self.theme = candidate
            self.update_swatch()

    def restore_default(self):
        self.theme = default_theme()
        self.name.setText(self.theme.name)
        self.update_swatch()

    def load_theme(self):
        path, _ = QFileDialog.getOpenFileName(self, "Load Studio theme", "", "Studio themes (*.json)")
        if path:
            try:
                self.theme = Theme.load(path)
                self.name.setText(self.theme.name)
                self.update_swatch()
            except (OSError, ValueError) as error:
                QMessageBox.warning(self, "Could not load theme", str(error))

    def save_theme(self):
        path, _ = QFileDialog.getSaveFileName(self, "Save Studio theme", self.name.text() + ".json", "Studio themes (*.json)")
        if path:
            try:
                Theme(self.name.text(), dict(self.theme.colors)).save(path)
            except (OSError, ValueError) as error:
                QMessageBox.warning(self, "Could not save theme", str(error))

    def accept(self):
        try:
            self.theme = Theme(self.name.text(), dict(self.theme.colors)).validate()
        except ValueError as error:
            QMessageBox.warning(self, "Check theme", str(error))
            return
        super().accept()
