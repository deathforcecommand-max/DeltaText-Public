"""A plain-text code editor with a gutter and ordinary Qt undo/redo."""

import re

from PySide6.QtCore import QEvent, QRect, QSize, Qt, Signal
from PySide6.QtGui import QColor, QFont, QFontDatabase, QPainter, QStandardItem, QStandardItemModel, QTextCharFormat, QTextCursor, QTextFormat
from PySide6.QtWidgets import QCompleter, QPlainTextEdit, QStyledItemDelegate, QStyleOptionViewItem, QTextEdit, QToolTip, QWidget

from deltatext.parser import RESERVED
from .syntax import spans, utf16_length
from .intelligence import completions, hover_description, in_literal_or_comment, open_blocks, signature_hint
from .settings import DEFAULTS


class CompletionDelegate(QStyledItemDelegate):
    def paint(self, painter, option, index):
        option = QStyleOptionViewItem(option)
        color = index.data(Qt.ItemDataRole.ForegroundRole)
        if color:
            from PySide6.QtGui import QPalette
            option.palette.setColor(QPalette.ColorRole.HighlightedText, color.color())
        super().paint(painter, option, index)


COMPLETIONS = sorted(RESERVED | {"else if", "end if", "end repeat", "end while", "end text",
                                "is not", "is greater than", "is less than",
                                "is greater than or equal to", "is less than or equal to",
                                "create file", "read file", "store in"})


def python_position(text, qt_position):
    return len(text.encode("utf-16-le", errors="surrogatepass")[:qt_position * 2].decode("utf-16-le", errors="ignore"))


class LineNumbers(QWidget):
    def __init__(self, editor):
        super().__init__(editor)
        self.editor = editor

    def sizeHint(self):
        return QSize(self.editor.gutter_width(), 0)

    def paintEvent(self, event):
        self.editor.paint_gutter(event)

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton and self.editor.options['debug_indicators']:
            block = self.editor.firstVisibleBlock()
            top = round(self.editor.blockBoundingGeometry(block).translated(self.editor.contentOffset()).top())
            while block.isValid():
                height = round(self.editor.blockBoundingRect(block).height())
                if top <= event.position().y() < top + height:
                    line = block.blockNumber() + 1
                    if line in self.editor.breakpoints:
                        self.editor.breakpoints.remove(line)
                    else:
                        self.editor.breakpoints.add(line)
                    self.editor.breakpoints_changed.emit()
                    self.update()
                    return
                top += height
                block = block.next()


class CodeEditor(QPlainTextEdit):
    editing_hint = Signal(str)
    breakpoints_changed = Signal()
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("codeEditor")
        self.setAccessibleName("DeltaText source editor")
        self.setLineWrapMode(QPlainTextEdit.LineWrapMode.NoWrap)
        families = set(QFontDatabase.families())
        family = next((name for name in ("Cascadia Code", "Consolas", "Courier New") if name in families), "monospace")
        font = QFont(family, 11)
        font.setStyleHint(QFont.StyleHint.Monospace)
        self.setFont(font)
        self.setTabStopDistance(self.fontMetrics().horizontalAdvance(" ") * 4)
        self.tab_width = 4
        self.auto_indent = True
        self.gutter = LineNumbers(self)
        self.error_line = None
        self.gutter_color = "#101D13"
        self.number_color = "#66856D"
        self.current_line_color = "#101D13"
        self.options = dict(DEFAULTS)
        self.completion_items = {}
        self.diagnostics = []
        self.analysis_checked = False
        self.last_source_text = ''
        self.breakpoints = set()
        self.execution_line = None
        self.theme = None
        self.module_directory = None
        self.completer = QCompleter(COMPLETIONS, self)
        self.completion_model = QStandardItemModel(self.completer)
        self.completer.setModel(self.completion_model)
        self.completer.setWidget(self)
        self.completer.setCaseSensitivity(Qt.CaseSensitivity.CaseInsensitive)
        self.completer.setCompletionMode(QCompleter.CompletionMode.PopupCompletion)
        self.completer.activated[str].connect(self.insert_completion)
        self.completer.popup().setItemDelegate(CompletionDelegate(self.completer.popup()))
        self.blockCountChanged.connect(self.update_margins)
        self.updateRequest.connect(self.update_gutter)
        self.cursorPositionChanged.connect(self.mark_lines)
        self.textChanged.connect(self.clear_error)
        self.update_margins()
        self.mark_lines()

    def gutter_width(self):
        return 18 + len(str(max(1, self.blockCount()))) * self.fontMetrics().horizontalAdvance("9")

    def toPlainText(self):
        # QTextDocument.toPlainText changes non-breaking spaces into ordinary
        # spaces. Literal data must survive editing and execution unchanged.
        return self.document().toRawText().replace("\u2029", "\n").replace("\u2028", "\n")

    def update_margins(self, *_):
        self.setViewportMargins(self.gutter_width(), 0, 0, 0)

    def update_gutter(self, rect, dy):
        if dy:
            self.gutter.scroll(0, dy)
        else:
            self.gutter.update(0, rect.y(), self.gutter.width(), rect.height())
        if rect.contains(self.viewport().rect()):
            self.update_margins()

    def resizeEvent(self, event):
        super().resizeEvent(event)
        rect = self.contentsRect()
        self.gutter.setGeometry(QRect(rect.left(), rect.top(), self.gutter_width(), rect.height()))

    def paint_gutter(self, event):
        painter = QPainter(self.gutter)
        painter.fillRect(event.rect(), QColor(self.gutter_color))
        painter.setFont(self.font())
        painter.setPen(QColor(self.number_color))
        block = self.firstVisibleBlock()
        top = round(self.blockBoundingGeometry(block).translated(self.contentOffset()).top())
        while block.isValid() and top <= event.rect().bottom():
            height = round(self.blockBoundingRect(block).height())
            if block.isVisible() and top + height >= event.rect().top():
                if self.options['debug_indicators'] and block.blockNumber() + 1 in self.breakpoints:
                    painter.setBrush(QColor('#FF4545'))
                    painter.drawEllipse(2, top + 3, 7, 7)
                issues = [item for item in self.diagnostics if item['line'] == block.blockNumber() + 1]
                if issues:
                    painter.fillRect(2, top + 4, 6, 6, QColor('#FF4545' if any(item['severity']=='error' for item in issues) else '#FFA340'))
                painter.drawText(0, top, self.gutter.width() - 9, self.fontMetrics().height(),
                                 Qt.AlignmentFlag.AlignRight, str(block.blockNumber() + 1))
            top += height
            block = block.next()

    def mark_lines(self):
        selection = QTextEdit.ExtraSelection()
        selection.format.setBackground(QColor(self.current_line_color))
        selection.format.setProperty(QTextFormat.Property.FullWidthSelection, True)
        selection.cursor = self.textCursor()
        selection.cursor.clearSelection()
        selections = [selection]
        if self.options['debug_indicators'] and self.execution_line:
            block = self.document().findBlockByNumber(self.execution_line - 1)
            if block.isValid():
                executing = QTextEdit.ExtraSelection()
                executing.cursor = QTextCursor(block)
                executing.format.setBackground(QColor('#203B25'))
                executing.format.setProperty(QTextFormat.Property.FullWidthSelection, True)
                selections.append(executing)
        for issue in self.diagnostics:
            block = self.document().findBlockByNumber(issue['line'] - 1)
            if block.isValid():
                marker = QTextEdit.ExtraSelection()
                marker.cursor = QTextCursor(block)
                position = min(len(block.text()), max(0, issue['column'] - 1))
                if issue['code'] == 'DT1002' and position:
                    # The missing period has no glyph. Mark the preceding
                    # character rather than selecting the next line break.
                    position -= 1
                marker.cursor.setPosition(block.position() + utf16_length(block.text()[:position]))
                if issue.get('end_line') and issue.get('end_column'):
                    ending = self.document().findBlockByNumber(issue['end_line']-1)
                    if ending.isValid():
                        stop = ending.position() + utf16_length(ending.text()[:max(0,issue['end_column']-1)])
                        marker.cursor.setPosition(stop, QTextCursor.MoveMode.KeepAnchor)
                elif position < len(block.text()):
                    marker.cursor.movePosition(QTextCursor.MoveOperation.NextCharacter, QTextCursor.MoveMode.KeepAnchor)
                marker.format.setUnderlineStyle(QTextCharFormat.UnderlineStyle.WaveUnderline)
                marker.format.setUnderlineColor(QColor('#FF4545' if issue['severity']=='error' else '#FFA340'))
                selections.append(marker)
        if self.error_line is not None:
            block = self.document().findBlockByNumber(self.error_line - 1)
            if block.isValid():
                error = QTextEdit.ExtraSelection()
                error.cursor = QTextCursor(block)
                error.format.setBackground(QColor("#3C1515"))
                error.format.setProperty(QTextFormat.Property.FullWidthSelection, True)
                selections.append(error)
        self.setExtraSelections(selections)

    def go_to_line(self, line, column=1):
        block = self.document().findBlockByNumber(max(0, line - 1))
        if block.isValid():
            cursor = QTextCursor(block)
            cursor.setPosition(block.position() + utf16_length(block.text()[:max(0, column - 1)]))
            self.setTextCursor(cursor)
            self.centerCursor()
            self.setFocus()

    def clear_error(self):
        source = self.toPlainText()
        if source == self.last_source_text:
            return
        self.last_source_text = source
        self.diagnostics = []
        self.analysis_checked = False
        self.error_line = None
        self.mark_lines()

    def code_context(self):
        text = self.toPlainText()
        if len(text) > 250_000:
            return False
        position = python_position(text, self.textCursor().position())
        return not in_literal_or_comment(text, position)

    def completion_prefix(self):
        text = self.textCursor().block().text()
        position = python_position(text, self.textCursor().positionInBlock())
        return re.search(r"[A-Za-z_]*$", text[:position]).group()

    def show_completions(self, manual=False):
        text = self.toPlainText()
        position = python_position(text, self.textCursor().position())
        entries, prefix, start = completions(text, position, self.module_directory, getattr(self, 'enabled_libraries', None))
        member = position > 0 and text[position-1] == '.' and bool(entries)
        if self.isReadOnly() or not self.options['autocomplete'] or not manual and (not self.options['auto_keywords'] or len(prefix) < 1 and not member):
            self.completer.popup().hide()
            return
        model = self.completion_model
        model.clear()
        self.completion_items = {}
        for entry in entries:
            label = entry.label + "  — " + entry.description
            item = QStandardItem(label)
            item.setToolTip(entry.description)
            from PySide6.QtGui import QBrush
            item.setForeground(QBrush(QColor(self.theme.colors[entry.category] if self.theme else '#459CFF')))
            model.appendRow(item)
            self.completion_items[label] = (entry, start, text)
        self.completer.setCompletionPrefix(prefix)
        if self.completer.completionCount():
            if self.theme:
                colors = self.theme.colors
                self.completer.popup().setStyleSheet(
                    f"QListView {{ background: {colors['editor']}; color: {colors['foreground']}; "
                    f"border: 1px solid {colors['border']}; selection-background-color: {colors['selection']}; }} "
                    f"QListView::item:selected {{ background: {colors['selection']}; }}")
            rect = self.cursorRect()
            rect.setWidth(min(760, max(420, self.completer.popup().sizeHintForColumn(0) + 30)))
            self.completer.complete(rect)
            self.completer.popup().setCurrentIndex(self.completer.completionModel().index(0, 0))
        else:
            self.completer.popup().hide()

    def insert_completion(self, text):
        if self.isReadOnly():
            return
        cursor = self.textCursor()
        item = self.completion_items.get(text)
        if item:
            entry, start, snapshot = item
            if snapshot != self.toPlainText():
                return
            cursor.setPosition(utf16_length(snapshot[:start]), QTextCursor.MoveMode.KeepAnchor)
            insertion = entry.insertion
        else:
            cursor.movePosition(QTextCursor.MoveOperation.Left, QTextCursor.MoveMode.KeepAnchor, len(self.completion_prefix()))
            insertion = text
        beginning = cursor.selectionStart()
        padding = re.match(r'[ \t]*', cursor.block().text()).group()
        insertion = insertion.replace('\n', '\n' + padding)
        cursor.beginEditBlock()
        cursor.insertText(insertion)
        cursor.endEditBlock()
        if '\n' in insertion:
            offset = insertion.find('\n') + 1 + len(padding) + self.tab_width
            cursor.setPosition(beginning + utf16_length(insertion[:offset]))
        self.setTextCursor(cursor)

    def event(self, event):
        if event.type() == QEvent.Type.ToolTip and self.options['hover_docs']:
            cursor = self.cursorForPosition(event.pos())
            cursor.select(QTextCursor.SelectionType.WordUnderCursor)
            word = cursor.selectedText()
            text = self.toPlainText()
            position = python_position(text, cursor.selectionStart())
            description = hover_description(word, text, position, self.module_directory)
            if description:
                QToolTip.showText(event.globalPos(), description, self)
            else:
                QToolTip.hideText()
            return True
        return super().event(event)

    def viewportEvent(self, event):
        if event.type() == QEvent.Type.ToolTip and self.options['hover_docs']:
            return self.event(event)
        return super().viewportEvent(event)

    def handle_pair(self, event):
        text = self.toPlainText()
        cursor = self.textCursor()
        position = python_position(text, cursor.position())
        before, after = text[:position], text[position:]
        key = event.text()
        enabled = self.options['pair_parens'] if key in ('(', ')', '[', ']') else self.options['pair_quotes']
        if not enabled:
            return False
        if key in ('(', '[', '"') and cursor.hasSelection():
            selected = cursor.selectedText().replace('\u2029', '\n')
            closing = {'(':')', '[':']', '"':'"'}[key]
            cursor.beginEditBlock()
            cursor.insertText(key + selected + closing)
            cursor.endEditBlock()
            self.setTextCursor(cursor)
            return True
        escaped = key == '"' and (len(before) - len(before.rstrip('\\'))) % 2 == 1
        delimiter_here = any(a == position and b == position + 1 and kind == 'punctuation' for a,b,kind in spans(text))
        if key in (')', ']', '"') and after.startswith(key) and delimiter_here and not escaped:
            cursor.movePosition(QTextCursor.MoveOperation.Right)
            self.setTextCursor(cursor)
            return True
        if key in ('(', '[', '"') and self.code_context() and not escaped:
            cursor.beginEditBlock()
            cursor.insertText(key + {'(':')', '[':']', '"':'"'}[key])
            cursor.movePosition(QTextCursor.MoveOperation.Left)
            cursor.endEditBlock()
            self.setTextCursor(cursor)
            self.completer.popup().hide()
            self.show_signature()
            return True
        if key == ')' and self.code_context():
            from .intelligence import masked_code
            code = masked_code(before)
            if code.count('(') <= code.count(')'):
                self.editing_hint.emit('This ) has no matching (. Add an opening ( or remove this closing character.')
        return False

    def show_signature(self):
        if self.options['hover_docs']:
            source = self.toPlainText()
            hint = signature_hint(source, python_position(source, self.textCursor().position()), self.module_directory)
            if hint: self.editing_hint.emit(hint)

    def set_font_size(self, size):
        font = self.font()
        font.setPointSize(size)
        self.setFont(font)
        self.setTabStopDistance(self.fontMetrics().horizontalAdvance(" ") * self.tab_width)
        self.update_margins()
        self.gutter.update()

    def indent_selection(self, backwards=False):
        cursor = self.textCursor()
        start, end = cursor.selectionStart(), cursor.selectionEnd()
        first = self.document().findBlock(start).blockNumber()
        final_block = self.document().findBlock(end)
        last = final_block.blockNumber()
        if end > start and end == final_block.position():
            last -= 1
        cursor.beginEditBlock()
        for number in range(last, first - 1, -1):
            block = self.document().findBlockByNumber(number)
            change = QTextCursor(block)
            if backwards:
                count = min(self.tab_width, len(block.text()) - len(block.text().lstrip(" ")))
                change.movePosition(QTextCursor.MoveOperation.Right, QTextCursor.MoveMode.KeepAnchor, count)
                change.removeSelectedText()
            else:
                change.insertText(" " * self.tab_width)
        cursor.endEditBlock()

    def keyPressEvent(self, event):
        if self.isReadOnly():
            super().keyPressEvent(event)
            return
        if event.key() == Qt.Key.Key_Backspace and not self.textCursor().hasSelection():
            text = self.toPlainText()
            position = python_position(text, self.textCursor().position())
            pair = text[max(0, position - 1):position + 1]
            delimiter_pair = any(a == position - 1 and kind == 'punctuation' for a,b,kind in spans(text))
            if pair in ('()', '[]', '""') and delimiter_pair and self.options['pair_parens' if pair != '""' else 'pair_quotes']:
                cursor = self.textCursor()
                cursor.beginEditBlock()
                cursor.deletePreviousChar()
                cursor.deleteChar()
                cursor.endEditBlock()
                self.setTextCursor(cursor)
                return
        if event.text() in ('(', ')', '[', ']', '"') and not event.modifiers() & (Qt.KeyboardModifier.ControlModifier | Qt.KeyboardModifier.AltModifier) and self.handle_pair(event):
            return
        if self.completer.popup().isVisible() and event.key() in (Qt.Key.Key_Enter, Qt.Key.Key_Return, Qt.Key.Key_Escape, Qt.Key.Key_Tab, Qt.Key.Key_Backtab):
            event.ignore()
            return
        if event.key() == Qt.Key.Key_Space and event.modifiers() & Qt.KeyboardModifier.ControlModifier:
            self.show_completions(True)
            return
        if event.key() == Qt.Key.Key_Tab:
            if self.textCursor().hasSelection():
                self.indent_selection()
            else:
                column = self.textCursor().positionInBlock()
                self.insertPlainText(" " * (self.tab_width - column % self.tab_width))
            return
        if event.key() == Qt.Key.Key_Backtab:
            self.indent_selection(True)
            return
        if event.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter) and (self.auto_indent or self.options['auto_blocks']):
            if not self.code_context():
                super().keyPressEvent(event)
                return
            cursor = self.textCursor()
            previous = cursor.block().text()[:cursor.positionInBlock()]
            padding = re.match(r"[ \t]*", previous).group() if self.auto_indent else ''
            from .intelligence import statements, masked_code
            parts=statements(previous+'\n')
            header=masked_code(parts[-2]).strip() if len(parts)>1 and not masked_code(parts[-1]).strip() else ''
            if re.match(r"(?:if|when|else|while|repeat|function|for|try|catch|with|then\s+(?:if|do))\b", header, re.IGNORECASE):
                padding += " " * self.tab_width
            cursor.beginEditBlock()
            cursor.insertText("\n" + padding)
            stack = open_blocks(self.toPlainText()[:python_position(self.toPlainText(), cursor.position())])
            if self.options['auto_blocks'] and stack and re.match(r'(if|when|while|repeat|function|for|with|try|then\s+(?:if|do))\b', header, re.I):
                kind = stack[-1]
                suffix = self.toPlainText()[python_position(self.toPlainText(), cursor.position()):]
                if not re.search(r'\bend\s+' + kind + r'\s*(?:\.|\n|$)', suffix, re.I):
                    anchor = cursor.position()
                    period = '.' if previous.rstrip().endswith('.') else ''
                    closing = '\n' + padding[:-self.tab_width]
                    if kind == 'try': closing += 'catch problem'+period+'\n' + padding + 'print problem.message'+period+'\n' + padding[:-self.tab_width]
                    cursor.insertText(closing + 'end ' + kind + period)
                    cursor.setPosition(anchor)
            cursor.endEditBlock()
            self.setTextCursor(cursor)
            return
        super().keyPressEvent(event)
        if event.text() and not event.modifiers() & (Qt.KeyboardModifier.ControlModifier | Qt.KeyboardModifier.AltModifier):
            self.show_completions()
            self.show_signature()
