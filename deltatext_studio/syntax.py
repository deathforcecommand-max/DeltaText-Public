"""Tolerant highlighting using the core lexer's exact word/number/text rules."""

from bisect import bisect_right
import re

from PySide6.QtCore import QTimer
from PySide6.QtGui import QColor, QSyntaxHighlighter, QTextCharFormat

from deltatext.lexer import _NUMBER, _TEXT_END, _WORD, quoted_end
from deltatext.parser import RESERVED, STATEMENTS
from deltatext.grammar_extension import NEW_WORDS
from deltatext.catalog import SYNTAX_METADATA,syntax_style

_NEXT_WORD=re.compile(r'\s*([A-Za-z_][A-Za-z0-9_]*)')
_WAS_ACTION=re.compile(r'\s+(?:not\s+)?(?:printed|changed|called|created)\b',re.I)
_CALL_AHEAD=re.compile(r'\s*\(')


def spans(source):
    result = []
    position = 0
    previous_word = ""
    before_previous_word = ""
    while position < len(source):
        start = position
        if source[position].isspace():
            position += 1
            continue
        if source.startswith("#!", position):
            end = source.find("\n", position)
            position = len(source) if end < 0 else end
            result.append((start, position, "comment"))
            continue
        if source[position] == '"':
            position, closed = quoted_end(source, position)
            result.append((start, start + 1, "punctuation"))
            end = position - 1 if closed else position
            if end > start + 1:
                result.append((start + 1, end, "literal"))
            if closed:
                result.append((position - 1, position, "punctuation"))
            previous_word = ""
            continue
        if match := _WORD.match(source, position):
            word = match.group().lower()
            position = match.end()
            if word == "text" and not (start>0 and source[start-1]=='.'):
                opening_end = position
                closing_start = None
                while end := _TEXT_END.search(source, position):
                    position = end.end()
                    if end.group().split()[1].lower() == "text":
                        closing_start = end.start()
                        break
                else:
                    position = len(source)
                result.append((start, opening_end, "ending"))
                if (closing_start or position) > opening_end:
                    result.append((opening_end, closing_start if closing_start is not None else position, "literal"))
                if closing_start is not None:
                    result.append((closing_start, position, "ending"))
                previous_word = ""
                continue
            elif start>0 and source[start-1]=='.':
                category='command' if _CALL_AHEAD.match(source,position) else 'variable'
            elif word == "end" or previous_word == "end" or before_previous_word=='end' and previous_word=='then':
                category = "ending"
            elif word in ('global','local'):
                following=_NEXT_WORD.match(source,position)
                alias=following[1].lower() if following else ''
                category=syntax_style(word) if alias in ('let','set','plet','pset') or previous_word not in ('let','set','plet','pset','print') else 'variable'
            elif word in ('then','do','check','when'):
                category='variable' if previous_word in ('set','let','pset','plet','print') or start and source[start-1]=='.' else 'control'
            elif word=='was':
                category=syntax_style(word) if _WAS_ACTION.match(source,position) or previous_word not in ('let','set','plet','pset','print') else 'variable'
            elif word in ('printed','changed','called','created'):
                category='operator' if previous_word=='was' or previous_word=='not' and before_previous_word=='was' else 'variable'
            elif word=='previous':category='operator' if previous_word not in ('let','set','plet','pset','print') else 'variable'
            elif word in ('true','false'):
                category=syntax_style(word)
            elif word == "to" and previous_word == "equal":
                category = "operator"
            elif word=='table' and previous_word=='create':category='mutable'
            elif word in SYNTAX_METADATA or word in NEW_WORDS or _CALL_AHEAD.match(source,position):category=syntax_style(word)
            elif word in RESERVED or word in STATEMENTS:
                category = "command"
            else:
                category = "variable"
            result.append((start, position, category))
            before_previous_word,previous_word=previous_word,word
            continue
        if match := _NUMBER.match(source, position):
            position = match.end()
            result.append((start, position, "number"))
        elif source[position:position + 2] in ("==", "!=",'>=','<=','**'):
            position += 2
            result.append((start, position, "operator"))
        elif source[position] in '=+-*/%<>':
            position += 1
            result.append((start, position, "operator"))
        elif source[position] in "()[]":
            position += 1
            result.append((start, position, "punctuation"))
        elif source[position] == "." and previous_word in ("if", "when", "repeat", "while",'function','for','with','try','do') and result and result[-1][2] == "ending":
            position += 1
            result.append((start, position, "ending"))
        else:
            position += 1
        previous_word = ""
    return result


def utf16_length(text):
    return len(text.encode("utf-16-le", errors="surrogatepass")) // 2


class DeltaHighlighter(QSyntaxHighlighter):
    def __init__(self, document, theme):
        super().__init__(document)
        self.theme = theme
        self.by_block = {}
        self.last_source = None
        self.enabled = True
        self.timer = QTimer(self)
        self.timer.setSingleShot(True)
        self.timer.setInterval(100)
        self.timer.timeout.connect(self.refresh)
        document.contentsChanged.connect(lambda: self.timer.start())
        self.refresh()

    def refresh(self):
        source = self.document().toPlainText()
        if source == self.last_source:
            return
        self.last_source = source
        # Very large documents remain editable/runnable; highlighting has a
        # bounded prefix so it cannot monopolize the GUI event loop.
        source = source[:250_000]
        offsets = [0]
        for character in source:
            offsets.append(offsets[-1] + (2 if ord(character) > 0xFFFF else 1))
        starts = [0] + [index + 1 for index, char in enumerate(source) if char == "\n"]
        self.by_block = {}
        for start, end, category in spans(source) if self.enabled else []:
            first = bisect_right(starts, start) - 1
            last = bisect_right(starts, max(start, end - 1)) - 1
            for number in range(first, last + 1):
                line_start = starts[number]
                a, b = max(start, line_start), min(end, starts[number + 1] - 1 if number + 1 < len(starts) else len(source))
                if b > a:
                    self.by_block.setdefault(number, []).append((offsets[a] - offsets[line_start],
                                                                offsets[b] - offsets[a], category))
        self.rehighlight()

    def highlightBlock(self, text):
        for start, count, category in self.by_block.get(self.currentBlock().blockNumber(), ()):
            form = QTextCharFormat()
            form.setForeground(QColor(self.theme.colors[category]))
            self.setFormat(start, count, form)

    def set_theme(self, theme):
        self.theme = theme
        self.last_source = None
        self.refresh()
