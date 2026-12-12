"""Validated interface/syntax colors and portable custom theme files."""

import json
import re
from dataclasses import dataclass
from pathlib import Path

from PySide6.QtCore import QIODevice, QSaveFile


DEFAULT_COLORS = {
    "background": "#080E0A", "editor": "#050906", "sidebar": "#101D13",
    "toolbar": "#13271A", "selection": "#203B25", "border": "#284630",
    "foreground": "#C5CCD1", "accent": "#80FF36", "console_background": "#000000",
    "console_text": "#80FF36", "error": "#FF4545", "warning": "#FFA340",
    "control": "#FF4545", "mutable": "#80FF36", "command": "#459CFF",
    "permanent": "#C084FC", "operator": "#FFA340", "number": "#FFE066",
    "literal": "#59E0DD", "ending": "#C5CCD1", "comment": "#66856D", "variable": "#EEEEEE",
    "punctuation": "#C5CCD1",
}

SYNTAX_KEYS = ("control", "mutable", "command", "permanent", "operator", "number",
               "literal", "ending", "comment", "variable", "punctuation")


def luminance(color):
    channels = [int(color[index:index + 2], 16) / 255 for index in (1, 3, 5)]
    channels = [value / 12.92 if value <= 0.04045 else ((value + 0.055) / 1.055) ** 2.4 for value in channels]
    return sum(channel * weight for channel, weight in zip(channels, (0.2126, 0.7152, 0.0722)))


def contrast(first, second):
    light, dark = sorted((luminance(first), luminance(second)), reverse=True)
    return (light + 0.05) / (dark + 0.05)


@dataclass(frozen=True)
class Theme:
    name: str
    colors: dict

    def validate(self):
        if not isinstance(self.name, str) or not self.name.strip() or len(self.name) > 80:
            raise ValueError("Give the theme a name between 1 and 80 characters.")
        if not isinstance(self.colors, dict) or set(self.colors) != set(DEFAULT_COLORS):
            raise ValueError("This theme must contain all Studio interface and syntax colors.")
        for key, value in self.colors.items():
            if not isinstance(value, str) or not re.fullmatch(r"#[0-9A-Fa-f]{6}", value):
                raise ValueError(f"{key} needs a color such as #80FF36.")
        pairs = [(key, "editor") for key in SYNTAX_KEYS]
        pairs += [("foreground", background) for background in ("background", "sidebar", "toolbar", "selection")]
        pairs += [(key, "console_background") for key in ("console_text", "error", "warning", "number", "foreground")]
        pairs += [("accent", "toolbar"), ("accent", "selection")]
        for foreground, background in pairs:
            if contrast(self.colors[foreground], self.colors[background]) < 4.5:
                raise ValueError(f"{foreground} is too difficult to read against {background}. Choose colors with more contrast.")
        return self

    def to_dict(self):
        return {"version": 1, "name": self.name, "colors": dict(self.colors)}

    @classmethod
    def from_dict(cls, data):
        if not isinstance(data, dict) or data.get("version") != 1:
            raise ValueError("This is not a supported DeltaText Studio theme file.")
        colors = data.get("colors")
        if isinstance(colors, dict) and set(colors) == set(DEFAULT_COLORS) - {"punctuation"}:
            colors = {**colors, "punctuation": DEFAULT_COLORS["punctuation"]}
        return cls(data.get("name"), colors).validate()

    @classmethod
    def load(cls, path):
        with Path(path).open("rb") as stream:
            data = stream.read(65_537)
        if len(data) > 65_536:
            raise ValueError("Theme files must be smaller than 64 KB.")
        return cls.from_dict(json.loads(data.decode("utf-8")))

    def save(self, path):
        self.validate()
        data = json.dumps(self.to_dict(), indent=2).encode("utf-8")
        output = QSaveFile(str(path))
        output.setDirectWriteFallback(False)
        if not output.open(QIODevice.OpenModeFlag.WriteOnly) or output.write(data) != len(data) or not output.commit():
            output.cancelWriting()
            raise OSError("Could not save the theme. Check the destination folder and permissions.")


def default_theme():
    return Theme("D.F Command", dict(DEFAULT_COLORS))


def presets():
    themes = {"D.F Command": default_theme()}
    for name, accent, selection, toolbar in (
        ("C.D.F", "#FF6868", "#321919", "#271313"),
        ("Ch.D.F", "#C084FC", "#281A32", "#211327"),
        ("D.F.K.F", "#FFA340", "#362819", "#271D13"),
        ("D.G.E.G", "#80FF36", "#203B25", "#13271A"),
        ("D.F.L.E.G", "#C5CCD1", "#29302C", "#1E2520"),
        ("D.F.L.E.A", "#EB7070", "#281717", "#221010"),
    ):
        colors = dict(DEFAULT_COLORS)
        colors["accent"] = accent
        colors["selection"] = selection
        colors["toolbar"] = toolbar
        themes[name] = Theme(name, colors)
    return themes


def stylesheet(theme):
    c = theme.colors
    return f"""
    QWidget {{ background: {c['background']}; color: {c['foreground']}; }}
    QToolBar {{ background: {c['toolbar']}; spacing: 6px; padding: 8px; border-bottom: 1px solid {c['border']}; }}
    QToolButton, QPushButton {{ padding: 6px 10px; border: 1px solid {c['border']}; border-radius: 4px; }}
    QToolButton:hover, QPushButton:hover {{ background: {c['selection']}; color: {c['accent']}; }}
    QToolButton:disabled, QPushButton:disabled {{ color: {c['comment']}; }}
    QPlainTextEdit {{ background: {c['editor']}; color: {c['variable']}; border: 1px solid {c['border']}; selection-background-color: {c['selection']}; selection-color: {c['foreground']}; }}
    QTreeView, QTextBrowser {{ background: {c['sidebar']}; border: 1px solid {c['border']}; }}
    QTreeView::item:selected, QMenu::item:selected, QComboBox QAbstractItemView::item:selected {{ background: {c['selection']}; color: {c['foreground']}; }}
    QTabBar::tab {{ background: {c['sidebar']}; padding: 9px 16px; border: 1px solid {c['border']}; }}
    QTabBar::tab:selected {{ background: {c['selection']}; color: {c['accent']}; }}
    QTabWidget::pane {{ border: 0; }}
    QSplitter::handle {{ background: {c['border']}; }}
    QMenu {{ background: {c['sidebar']}; padding: 6px; }}
    QLineEdit, QSpinBox, QComboBox {{ background: {c['editor']}; color: {c['foreground']}; padding: 5px; border: 1px solid {c['border']}; selection-background-color: {c['selection']}; }}
    QToolTip {{ background: {c['sidebar']}; color: {c['foreground']}; border: 1px solid {c['border']}; }}
    """
