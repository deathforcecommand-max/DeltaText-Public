"""Find/replace, preferences, and local documentation windows."""

from pathlib import Path

from PySide6.QtGui import QTextCursor, QTextDocument
from PySide6.QtWidgets import (QCheckBox, QComboBox, QDialog, QDialogButtonBox, QFormLayout,
                               QHBoxLayout, QLabel, QLineEdit, QPushButton, QSpinBox,
                               QTextBrowser, QVBoxLayout, QScrollArea, QWidget)


ROOT = Path(__file__).resolve().parents[1]


class FindDialog(QDialog):
    def __init__(self, window):
        super().__init__(window)
        self.window = window
        self.setWindowTitle("Find and replace")
        self.setModal(False)
        layout = QVBoxLayout(self)
        form = QFormLayout()
        self.search = QLineEdit()
        self.replacement = QLineEdit()
        form.addRow("Find", self.search)
        form.addRow("Replace with", self.replacement)
        layout.addLayout(form)
        self.case_sensitive = QCheckBox("Match case")
        self.whole_words = QCheckBox("Whole words")
        layout.addWidget(self.case_sensitive)
        layout.addWidget(self.whole_words)
        buttons = QHBoxLayout()
        for title, callback in (("Previous", lambda: self.find(True)), ("Next", self.find),
                                 ("Replace", self.replace_one), ("Replace all", self.replace_all)):
            button = QPushButton(title)
            button.clicked.connect(callback)
            buttons.addWidget(button)
        layout.addLayout(buttons)
        self.result = QLabel("Search the current editor tab.")
        layout.addWidget(self.result)
        self.search.returnPressed.connect(self.find)

    def flags(self, backwards=False):
        flags = QTextDocument.FindFlag(0)
        if backwards:
            flags |= QTextDocument.FindFlag.FindBackward
        if self.case_sensitive.isChecked():
            flags |= QTextDocument.FindFlag.FindCaseSensitively
        if self.whole_words.isChecked():
            flags |= QTextDocument.FindFlag.FindWholeWords
        return flags

    def find(self, backwards=False):
        editor = self.window.current_editor()
        if editor is None or not self.search.text():
            self.result.setText("Enter the text you want to find.")
            return False
        flags = self.flags(backwards)
        found = editor.find(self.search.text(), flags)
        if not found:
            old = editor.textCursor()
            cursor = QTextCursor(editor.document())
            cursor.movePosition(QTextCursor.MoveOperation.End if backwards else QTextCursor.MoveOperation.Start)
            editor.setTextCursor(cursor)
            found = editor.find(self.search.text(), flags)
            if not found:
                editor.setTextCursor(old)
        self.result.setText("Match selected." if found else "No matches in this tab.")
        return found

    def replace_one(self):
        editor = self.window.current_editor()
        if editor is None or not self.search.text():
            return
        cursor = editor.textCursor()
        match = editor.document().find(self.search.text(), cursor.selectionStart(), self.flags())
        same = not match.isNull() and match.selectionStart() == cursor.selectionStart() and match.selectionEnd() == cursor.selectionEnd()
        if same:
            cursor.insertText(self.replacement.text())
            editor.setTextCursor(cursor)
        self.find()

    def replace_all(self):
        editor = self.window.current_editor()
        if editor is None or not self.search.text():
            self.result.setText("Enter the text you want to replace.")
            return 0
        positions = []
        cursor = QTextCursor(editor.document())
        while True:
            cursor = editor.document().find(self.search.text(), cursor, self.flags())
            if cursor.isNull():
                break
            positions.append((cursor.selectionStart(), cursor.selectionEnd()))
        edit = QTextCursor(editor.document())
        edit.beginEditBlock()
        for start, end in reversed(positions):
            edit.setPosition(start)
            edit.setPosition(end, QTextCursor.MoveMode.KeepAnchor)
            edit.insertText(self.replacement.text())
        edit.endEditBlock()
        self.result.setText(f"Replaced {len(positions)} matches. Undo restores all of them.")
        return len(positions)


class PreferencesDialog(QDialog):
    def __init__(self, preferences, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Editor settings")
        layout = QVBoxLayout(self)
        self.resize(570, 680)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        body = QWidget()
        layout.addWidget(scroll)
        scroll.setWidget(body)
        content = QVBoxLayout(body)
        form = QFormLayout()
        self.controls = {}
        for key, title, minimum, maximum in (("font_size", "Font size", 8, 32),
                                             ("tab_width", "Spaces per indent", 2, 8),
                                             ("max_steps", "Program step limit", 1, 1_000_000_000)):
            control = QSpinBox()
            control.setRange(minimum, maximum)
            control.setValue(preferences[key])
            form.addRow(title, control)
            self.controls[key] = control
        content.addLayout(form)
        for key, title in (("auto_indent", "Automatically indent new code lines"),
                            ("word_wrap", "Wrap long lines in the editor"),
                            ("protect_sources", "Protect open source files from program writes"),
                            ('autocomplete', 'Enable completion suggestions'),
                            ('auto_keywords', 'Automatically show keyword and symbol suggestions'),
                            ('auto_blocks', 'Automatically insert matching block endings on Enter'),
                            ('pair_parens', 'Automatically pair parentheses and square brackets'),
                            ('pair_quotes', 'Automatically pair double quotation marks'),
                            ('live_check', 'Check syntax while typing'),
                            ('recommendations', 'Show repair recommendations'),
                            ('quick_fixes', 'Enable previewed quick fixes'),
                            ('hover_docs', 'Show documentation on hover'),
                            ('debug_indicators', 'Show debugger indicators'),
                            ('syntax_highlighting', 'Enable syntax highlighting')):
            control = QCheckBox(title)
            control.setChecked(preferences[key])
            content.addWidget(control)
            self.controls[key] = control
        note = QLabel("Run uses a copy of your current editor contents. Programs can still create or replace data files. Stop does not undo completed writes.")
        note.setWordWrap(True)
        content.addWidget(note)
        verbosity = QComboBox()
        verbosity.addItems(['brief', 'normal', 'detailed'])
        verbosity.setCurrentText(preferences['diagnostic_verbosity'])
        self.controls['diagnostic_verbosity'] = verbosity
        form.addRow('Diagnostic detail', verbosity)
        reset = QPushButton('Restore default editor settings')
        def restore():
            from .settings import DEFAULTS
            for key, control in self.controls.items():
                if isinstance(control, QCheckBox):
                    control.setChecked(DEFAULTS[key])
                elif isinstance(control, QComboBox):
                    control.setCurrentText(DEFAULTS[key])
                else:
                    control.setValue(DEFAULTS[key])
        reset.clicked.connect(restore)
        content.addWidget(reset)
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

    def values(self):
        return {key: control.isChecked() if isinstance(control, QCheckBox) else control.currentText() if isinstance(control, QComboBox) else control.value()
                for key, control in self.controls.items()}


class GuideDialog(QDialog):
    def __init__(self, initial="Beginner's guide", parent=None, files=None):
        super().__init__(parent)
        self.setWindowTitle("DeltaText Studio — Field Manual")
        self.resize(860, 720)
        from deltatext.catalog import documentation_for
        self.files = files if files is not None else documentation_for('general')
        if initial not in self.files: initial = next(iter(self.files))
        layout = QVBoxLayout(self)
        self.choice = QComboBox()
        self.choice.addItems(list(self.files))
        self.browser = QTextBrowser()
        self.browser.setOpenExternalLinks(False)
        layout.addWidget(self.choice)
        layout.addWidget(self.browser)
        self.choice.currentTextChanged.connect(self.show_guide)
        self.choice.setCurrentText(initial)
        self.show_guide(initial)

    def show_guide(self, name):
        try:
            text = (ROOT / "docs" / self.files[name]).read_text(encoding="utf-8")
        except (OSError, UnicodeError):
            text = "# Guide unavailable\nThis installation is missing its documentation files."
        self.browser.setMarkdown(text)
        import re
        from .syntax import spans, utf16_length
        from .themes import default_theme
        from PySide6.QtGui import QColor, QTextCharFormat
        theme = getattr(self.parent(), 'theme', default_theme())
        plain = self.browser.document().toPlainText()
        search_start = 0
        for match in re.finditer(r'^```dt\n(.*?)^```', text, re.M | re.S):
            code = match[1].strip()
            start = plain.find(code, search_start)
            if start < 0:
                continue
            for a, b, category in spans(code):
                cursor = QTextCursor(self.browser.document())
                cursor.setPosition(utf16_length(plain[:start + a]))
                cursor.setPosition(utf16_length(plain[:start + b]), QTextCursor.MoveMode.KeepAnchor)
                form = QTextCharFormat()
                form.setForeground(QColor(theme.colors[category]))
                cursor.mergeCharFormat(form)
            search_start = start + len(code)
