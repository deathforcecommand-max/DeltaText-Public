"""Tokenization, including decimal punctuation and unquoted text literals."""

import re
from dataclasses import dataclass

from .errors import DeltaTextError


@dataclass(frozen=True)
class Token:
    kind: str
    value: str
    line: int
    column: int

    @property
    def word(self):
        return self.value.lower() if self.kind == "WORD" else ""


class TokenStream(list):
    """Original tokens plus source spans; no tokens for blank/comment lines."""
    def __init__(self):
        super().__init__()
        self.starts, self.ends, self.end_lines = [], [], []


_WORD = re.compile(r"[A-Za-z_][A-Za-z0-9_]*")
_NUMBER = re.compile(r"[0-9]+(?:\.[0-9]+)?")
_TEXT_END = re.compile(
    r"(?<![A-Za-z0-9_])end\s+(?:end|text)(?![A-Za-z0-9_])",
    re.IGNORECASE,
)


def quoted_end(source, start):
    """Shared tolerant delimiter scan for the lexer and Studio."""
    position = start + 1
    while position < len(source):
        if source[position] == "\\":
            position += 2
        elif source[position] == '"':
            return position + 1, True
        else:
            position += 1
    return len(source), False


def _trim_separator(value):
    """Remove one framing whitespace character (CRLF counts as one)."""
    if value.startswith("\r\n"):
        value = value[2:]
    elif value and value[0].isspace():
        value = value[1:]
    if value.endswith("\r\n"):
        value = value[:-2]
    elif value and value[-1].isspace():
        value = value[:-1]
    return value


class Lexer:
    def __init__(self, source, filename="<source>"):
        self.source = source
        self.filename = filename
        self.position = 0
        self.line = 1
        self.column = 1

    def _advance(self, count):
        part = self.source[self.position:self.position + count]
        self.line += part.count("\n")
        self.column = len(part.rsplit("\n", 1)[-1]) + 1 if "\n" in part else self.column + count
        self.position += count

    def _text(self, start):
        parts = []
        while match := _TEXT_END.search(self.source, self.position):
            parts.append(self.source[self.position:match.start()])
            words = match.group().split()
            if words[1].lower() == "end":
                # Quoting the word 'end' also allows literals ending in 'end'.
                parts.append(words[1])
                self._advance(match.end() - self.position)
                continue
            self._advance(match.end() - self.position)
            return Token("TEXT", _trim_separator("".join(parts)), start.line, start.column)
        raise DeltaTextError(
            "This text literal is missing end text.", filename=self.filename,
            line=start.line, column=start.column,
            suggestion="Close the literal with end text. A final period is optional at a line ending.",
            incomplete=True,
        )

    def tokenize(self):
        tokens = self.tokens = TokenStream()
        while self.position < len(self.source):
            if len(tokens.ends) < len(tokens):
                tokens.ends.append(self.position); tokens.end_lines.append(self.line)
            char = self.source[self.position]
            if char.isspace():
                self._advance(1)
                continue
            if self.source.startswith("#!", self.position):
                end = self.source.find("\n", self.position)
                self._advance((len(self.source) if end == -1 else end) - self.position)
                continue
            tokens.starts.append(self.position)
            start = Token("", "", self.line, self.column)
            if char == '"':
                end, closed = quoted_end(self.source, self.position)
                if not closed:
                    raise DeltaTextError("This quoted string is missing a closing quotation mark.",
                                         filename=self.filename, line=start.line, column=start.column,
                                         suggestion='Add a matching double quotation mark.', incomplete=True)
                raw = self.source[self.position + 1:end - 1]
                value, index = [], 0
                escapes = {'"': '"', "\\": "\\", "n": "\n", "r": "\r", "t": "\t"}
                while index < len(raw):
                    if raw[index] == "\\":
                        index += 1
                        if raw[index] not in escapes:
                            preceding = self.source[:self.position + index]
                            raise DeltaTextError(f"The escape sequence \\{raw[index]} is not supported.",
                                                 filename=self.filename, line=preceding.count('\n')+1,
                                                 column=len(preceding.rsplit('\n',1)[-1])+1,
                                                 suggestion='Use \\" for a quote, \\\\ for a backslash, or \\n, \\r, \\t.')
                        value.append(escapes[raw[index]])
                    else:
                        value.append(raw[index])
                    index += 1
                tokens.append(Token("TEXT", "".join(value), start.line, start.column))
                self._advance(end - self.position)
                continue
            if match := _WORD.match(self.source, self.position):
                value = match.group()
                property_word = self.position>0 and self.source[self.position-1]=='.'
                self._advance(len(value))
                tokens.append(self._text(start) if value.lower() == "text" and not property_word
                              else Token("WORD", value, start.line, start.column))
                continue
            if match := _NUMBER.match(self.source, self.position):
                value = match.group()
                if len(value) > 256:
                    raise DeltaTextError("A number may contain at most 256 characters.",
                                         filename=self.filename, line=start.line, column=start.column,
                                         code='DT4001', title='Numeric literal limit',
                                         suggestion='Use a shorter numeric literal, with at most 256 characters.')
                tokens.append(Token("NUMBER", value, start.line, start.column))
                self._advance(len(value))
                continue
            pair = self.source[self.position:self.position + 2]
            kind = {"==": "EQ", "!=": "NE", '>=':'GE', '<=':'LE', '**':'POWER'}.get(pair)
            if kind:
                tokens.append(Token(kind, pair, start.line, start.column))
                self._advance(2)
                continue
            kind = {".": "DOT", ",": "COMMA", "=": "ASSIGN", "(": "LPAREN", ")": "RPAREN",
                    '[':'LBRACKET', ']':'RBRACKET', '+':'PLUS', '-':'MINUS', '*':'MULTIPLY', '/':'DIVIDE', '%':'MODULO', '>':'GT', '<':'LT'}.get(char)
            if kind:
                tokens.append(Token(kind, char, start.line, start.column))
                self._advance(1)
                continue
            if char in '<>+-*/':
                spelling = pair if char in '<>' and pair.endswith('=') else char
                replacement = {'<':'is less than', '<=':'is less than or equal to',
                               '>':'is greater than', '>=':'is greater than or equal to',
                               '+':'plus', '-':'minus', '*':'multiply', '/':'divide'}[spelling]
                raise DeltaTextError(f'The operator {spelling!r} is not supported. DeltaText uses English words for this operation.',
                                     filename=self.filename, line=start.line, column=start.column,
                                     code='DT1008' if char in '<>' else 'DT1015', title='Unsupported operator spelling',
                                     suggestion=f'Use {replacement} instead of {spelling}.',
                                     details={'repair':{'start':self.position, 'end':self.position+len(spelling),
                                                        'replacement':' '+replacement+' '}})
            raise DeltaTextError(
                f"The character {char!r} is not part of DeltaText syntax.",
                filename=self.filename, line=start.line, column=start.column,
                suggestion="Use English operators, or put literal content between text and end text.",
            )
        if len(tokens.ends) < len(tokens):
            tokens.ends.append(self.position); tokens.end_lines.append(self.line)
        tokens.starts.append(self.position); tokens.ends.append(self.position); tokens.end_lines.append(self.line)
        tokens.append(Token("EOF", "", self.line, self.column))
        return tokens
