"""Problems list, readable explanations, and explicitly accepted repair previews."""

from html import escape
from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (QComboBox, QDialog, QDialogButtonBox, QHBoxLayout, QLabel,
                               QPushButton, QSplitter, QTextBrowser, QTreeWidget, QTreeWidgetItem,
                               QVBoxLayout, QWidget)

from deltatext.diagnostics import apply_fix
from .editor import CodeEditor
from .syntax import DeltaHighlighter
from .editing import copy_all_text


class FixPreview(QDialog):
    def __init__(self, source, fix, theme, parent=None):
        super().__init__(parent)
        self.setWindowTitle('Preview suggested repair')
        self.resize(980, 570)
        layout = QVBoxLayout(self)
        label = QLabel(fix['title'] + '\nReview the change. Applying it is one undoable edit.')
        label.setWordWrap(True)
        layout.addWidget(label)
        split = QSplitter()
        self.repaired = apply_fix(source, fix)
        for title, text in (('Current code', source), ('Proposed code', self.repaired)):
            pane = QWidget()
            contents = QVBoxLayout(pane)
            contents.setContentsMargins(0, 0, 0, 0)
            contents.addWidget(QLabel(title))
            editor = CodeEditor()
            editor.setReadOnly(True)
            editor.setPlainText(text)
            editor.highlighter = DeltaHighlighter(editor.document(), theme)
            contents.addWidget(editor)
            split.addWidget(pane)
        layout.addWidget(split, 1)
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Apply | QDialogButtonBox.StandardButton.Cancel)
        buttons.button(QDialogButtonBox.StandardButton.Apply).clicked.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)


class ProblemsPanel(QWidget):
    navigate = Signal(int, int)
    fix_requested = Signal(dict)

    def __init__(self, theme, parent=None):
        super().__init__(parent)
        self.theme = theme
        self.items = []
        self.checked = False
        self.allow_fixes = True
        self.recommendations = True
        self.verbosity = 'normal'
        layout = QVBoxLayout(self)
        layout.setContentsMargins(4, 4, 4, 4)
        row = QHBoxLayout()
        self.counts = QLabel('Syntax checks appear here.')
        row.addWidget(self.counts)
        row.addStretch()
        self.copy_button = QPushButton('Copy Details')
        self.copy_button.setToolTip('Copy the displayed error explanation and suggested corrections.')
        self.copy_button.clicked.connect(lambda:copy_all_text(self.details))
        row.addWidget(self.copy_button)
        self.filter = QComboBox()
        self.filter.addItems(['All', 'Errors', 'Warnings', 'Information'])
        self.filter.currentIndexChanged.connect(self.render)
        row.addWidget(self.filter)
        self.apply = QPushButton('Preview Suggested Fix…')
        self.apply.setEnabled(False)
        self.apply.clicked.connect(self.request_fix)
        row.addWidget(self.apply)
        layout.addLayout(row)
        split = QSplitter()
        self.tree = QTreeWidget()
        self.tree.setHeaderLabels(['Severity / code', 'Problem', 'Line : column'])
        self.tree.setColumnWidth(0, 150)
        self.tree.setColumnWidth(1, 340)
        self.tree.itemSelectionChanged.connect(self.show_detail)
        self.tree.itemClicked.connect(self.clicked)
        self.details = QTextBrowser()
        split.addWidget(self.tree)
        split.addWidget(self.details)
        layout.addWidget(split)

    def set_items(self, items, *, checked=True):
        self.items = items
        self.checked = checked
        self.render()

    def render(self, *_):
        self.tree.clear()
        self.details.clear()
        self.apply.setEnabled(False)
        counts = {kind: sum(item['severity'] == kind for item in self.items) for kind in ('error', 'warning', 'info')}
        empty = ('Syntax checked — no current issues. Runtime checks still apply.' if self.checked
                 else 'Not checked yet. Use F6 or enable live checks.')
        self.counts.setText(f"{counts['error']} errors · {counts['warning']} warnings · {counts['info']} information" if self.items else empty)
        self.counts.setStyleSheet('color: ' + self.theme.colors['console_text' if not self.items and self.checked else 'foreground'])
        allowed = (None, 'error', 'warning', 'info')[self.filter.currentIndex()]
        for item in self.items:
            if allowed and item['severity'] != allowed:
                continue
            row = QTreeWidgetItem([item['severity'].title() + ' ' + item['code'], item['title'], f"{item['line']} : {item['column']}"])
            row.setData(0, Qt.ItemDataRole.UserRole, item)
            color = self.theme.colors[{'error':'error', 'warning':'warning', 'info':'command'}[item['severity']]]
            row.setForeground(0, QColor(color))
            detail = QTreeWidgetItem(['Explanation', item['explanation'], ''])
            detail.setData(0, Qt.ItemDataRole.UserRole, item)
            row.addChild(detail)
            self.tree.addTopLevelItem(row)

    def selected(self):
        item = self.tree.currentItem()
        return item.data(0, Qt.ItemDataRole.UserRole) if item else None

    def show_detail(self):
        item = self.selected()
        if not item:
            return
        text = f"<b>{escape(item['code'] + ': ' + item['title'])}</b><p>{escape(item['explanation'])}</p>"
        if self.verbosity != 'brief':
            text += f"<p>{escape(item['filename'])} — line {item['line']}, column {item['column']}</p><pre>{escape(item['excerpt'])}</pre>"
        if self.recommendations:
            text += '<p><b>Suggestion:</b> ' + escape(item['suggestion']) + '</p>'
        examples = item.get('examples') or ([{'title':'Possible corrected example', 'code':item['example'], 'explanation':''}]
                                           if item.get('example') else [])
        if self.recommendations and self.verbosity != 'brief' and examples:
            from .intelligence import highlighted_html
            text += '<p><b>Recommended corrections:</b></p>'
            for example in examples:
                text += ('<p><b>' + escape(example['title']) + '</b></p><pre>'
                         + highlighted_html(example['code'], self.theme) + '</pre><p>'
                         + escape(example['explanation']) + '</p>')
        self.details.setHtml(text)
        self.apply.setEnabled(self.allow_fixes and bool(item.get('fixes')))

    def clicked(self, item, _column):
        value = item.data(0, Qt.ItemDataRole.UserRole)
        if value:
            self.navigate.emit(value['line'], value['column'])

    def request_fix(self):
        selected = self.selected()
        if self.allow_fixes and selected and selected.get('fixes'):
            self.fix_requested.emit(selected['fixes'][0])
