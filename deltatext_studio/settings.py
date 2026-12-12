"""Local preferences with validation and atomic replacement."""

import json
import os
from pathlib import Path

from PySide6.QtCore import QIODevice, QSaveFile, QStandardPaths

from .themes import Theme, default_theme


DEFAULTS = {"font_size": 12, "tab_width": 4, "auto_indent": True, "word_wrap": False,
            "max_steps": 100_000, "protect_sources": True}
DEFAULTS.update(autocomplete=True, auto_keywords=True, auto_blocks=False, pair_parens=True,
                pair_quotes=True, live_check=True, recommendations=True, quick_fixes=True,
                hover_docs=True, debug_indicators=True, syntax_highlighting=True,
                diagnostic_verbosity="normal")
DEFAULTS['explorer_hidden'] = []


class SettingsStore:
    def __init__(self, path=None):
        self.path = Path(path or os.environ.get("DELTATEXT_STUDIO_SETTINGS") or
                         Path(QStandardPaths.writableLocation(QStandardPaths.StandardLocation.AppLocalDataLocation)) / "preferences.json")

    def load(self):
        values, theme, warning = dict(DEFAULTS), default_theme(), None
        try:
            if self.path.exists():
                data = self.path.read_text(encoding="utf-8")
                if len(data) > 100_000:
                    raise ValueError("The preferences file is too large.")
                data = json.loads(data)
                for key, default in DEFAULTS.items():
                    value = data.get(key, default)
                    if type(value) is not type(default):
                        raise ValueError(f"Invalid {key} preference.")
                    values[key] = value
                if not 8 <= values["font_size"] <= 32 or not 2 <= values["tab_width"] <= 8 or not 1 <= values["max_steps"] <= 1_000_000_000:
                    raise ValueError("An editor setting is outside its supported range.")
                if values['diagnostic_verbosity'] not in ('brief', 'normal', 'detailed'):
                    raise ValueError('Choose brief, normal, or detailed diagnostics.')
                if any(not isinstance(path, str) or not path or '\0' in path or not Path(path).is_absolute()
                       for path in values['explorer_hidden']):
                    raise ValueError('Hidden explorer items must be absolute file paths.')
                if "theme" in data:
                    theme = Theme.from_dict(data["theme"])
        except (OSError, ValueError, TypeError, AttributeError) as error:
            values, theme = dict(DEFAULTS), default_theme()
            warning = f"Preferences could not be loaded; defaults were restored. {error}"
        return values, theme, warning

    def save(self, values, theme):
        self.path.parent.mkdir(parents=True, exist_ok=True)
        data = json.dumps({**values, "theme": theme.to_dict()}, indent=2).encode("utf-8")
        if len(data) > 100_000:
            raise OSError('The preferences are too large to save. Restore some hidden explorer items first.')
        output = QSaveFile(str(self.path))
        output.setDirectWriteFallback(False)
        if not output.open(QIODevice.OpenModeFlag.WriteOnly) or output.write(data) != len(data) or not output.commit():
            output.cancelWriting()
            raise OSError("Could not save application preferences.")
