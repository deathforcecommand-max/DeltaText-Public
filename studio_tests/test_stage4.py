import tempfile
import unittest
from pathlib import Path

from deltatext_studio.settings import SettingsStore
from deltatext_studio.syntax import spans, utf16_length
from deltatext_studio.themes import Theme, default_theme, presets


class ThemeAndHighlightTests(unittest.TestCase):
    def test_all_presets_are_readable(self):
        for theme in presets().values():
            self.assertIs(theme.validate(), theme)

    def test_theme_round_trip_and_low_contrast_rejection(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "theme.json"
            theme = default_theme()
            theme.save(path)
            self.assertEqual(Theme.load(path), theme)
        colors = dict(default_theme().colors)
        colors["literal"] = colors["editor"]
        with self.assertRaisesRegex(ValueError, "contrast"):
            Theme("Unreadable", colors).validate()

    def test_comments_and_literals_protect_keywords_and_symbols(self):
        source = "#! set 123 ==\nprint text if, set. #! 12 end end text end text. plet year to 4089."
        tokens = [(source[a:b], category) for a, b, category in spans(source)]
        self.assertEqual(tokens[0], ("#! set 123 ==", "comment"))
        literal = next(value for value, category in tokens if category == "literal")
        self.assertEqual(literal, " if, set. #! 12 end end text ")
        self.assertIn(("plet", "permanent"), tokens)
        self.assertIn(("4089", "number"), tokens)

    def test_multiline_and_unfinished_text(self):
        for source in ("print text first\nif set end\ntext.", "print text unfinished\nif set"):
            tokens = spans(source)
            self.assertEqual(sum(category == "literal" for _, _, category in tokens), 1)
            self.assertFalse(any(category == "control" for _, _, category in tokens))

    def test_block_endings_and_only_implemented_commands(self):
        source = "end if. set value to 1. let value to 2. call greet."
        tokens = [(source[a:b], category) for a, b, category in spans(source)]
        self.assertEqual(tokens[:2], [("end", "ending"), ("if", "ending")])
        self.assertIn(("call", "command"), tokens)
        self.assertIn(("set", "mutable"), tokens)
        self.assertIn(("let", "mutable"), tokens)

    def test_unicode_positions_use_qt_utf16_units(self):
        self.assertEqual(utf16_length("A😀B"), 4)

    def test_preferences_save_restore_and_bad_data_fallback(self):
        with tempfile.TemporaryDirectory() as folder:
            store = SettingsStore(Path(folder) / "preferences.json")
            values, theme, warning = store.load()
            self.assertIsNone(warning)
            values["font_size"] = 17
            store.save(values, theme)
            loaded, restored, warning = store.load()
            self.assertEqual(loaded["font_size"], 17)
            self.assertEqual(restored, theme)
            store.path.write_text('{"font_size": "bad"}')
            loaded, _, warning = store.load()
            self.assertEqual(loaded["font_size"], 12)
            self.assertIsNotNone(warning)
