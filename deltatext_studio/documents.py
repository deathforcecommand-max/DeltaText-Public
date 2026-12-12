"""Lossless source loading, conflict detection, and atomic editor saves."""

import hashlib
import re
from bisect import bisect_left, bisect_right
from collections import Counter
from difflib import SequenceMatcher
from pathlib import Path

from PySide6.QtCore import QIODevice, QSaveFile


MAX_SOURCE_BYTES = 5 * 1024 * 1024
SEPARATOR = re.compile(r"\r\n|\r|\n|\u2028|\u2029")


def diagnostics_for_display(source, items):
    """Map worker source locations and repairs to Qt's displayed paragraphs."""
    from deltatext.diagnostics import offset
    displayed = SEPARATOR.sub('\n', source)
    if displayed == source:
        return items
    crlf_ends = [match.end() for match in re.finditer('\r\n', source)]
    newlines = [index for index, character in enumerate(displayed) if character == '\n']
    def position(raw):
        return raw - bisect_right(crlf_ends, raw)
    result = []
    for item in items:
        item = dict(item)
        if item.get('end_line') and item.get('end_column'):
            stop = position(offset(source,item['end_line'],item['end_column']))
            end_row = bisect_left(newlines,stop)
            item['end_line'] = end_row+1
            item['end_column'] = stop-(newlines[end_row-1]+1 if end_row else 0)+1
        at = position(offset(source, item['line'], item['column']))
        row = bisect_left(newlines, at)
        item['line'] = row + 1
        item['column'] = at - (newlines[row - 1] + 1 if row else 0) + 1
        item['fixes'] = [{**fix, 'start': position(fix['start']), 'end': position(fix['end']),
                          'replacement': SEPARATOR.sub('\n', fix['replacement'])}
                         for fix in item.get('fixes') or []]
        result.append(item)
    return result


class DocumentError(Exception):
    pass


class ExternalChange(DocumentError):
    pass


def digest(data):
    return hashlib.sha256(data).digest()


class SourceDocument:
    def __init__(self):
        self.path = None
        self.module_origin = None
        self.original = ""
        self.bom = False
        self.fingerprint = None

    @property
    def display_text(self):
        return SEPARATOR.sub("\n", self.original)

    @classmethod
    def load(cls, path):
        document = cls()
        document.path = Path(path).resolve()
        try:
            with document.path.open("rb") as stream:
                data = stream.read(MAX_SOURCE_BYTES + 1)
            if len(data) > MAX_SOURCE_BYTES:
                raise DocumentError("This editor supports source files up to 5 MB. Your file has not been changed.")
            document.bom = data.startswith(b"\xef\xbb\xbf")
            document.original = data.decode("utf-8-sig")
            document.fingerprint = digest(data)
        except (OSError, UnicodeError) as error:
            raise DocumentError(f"Could not open this UTF-8 source file: {error}") from None
        return document

    def source_for(self, text):
        """Preserve original line endings, including unchanged mixed-newline text.

        Qt presents LF-separated paragraphs. Equal lines keep their original
        separators; replaced lines inherit corresponding old separators and
        newly inserted lines use the document's dominant separator.
        """
        if text == self.display_text:
            return self.original
        old_lines = SEPARATOR.split(self.original)
        separators = SEPARATOR.findall(self.original)
        default = Counter(separators).most_common(1)[0][0] if separators else "\n"
        new_lines = text.split("\n")
        endings = [default] * max(0, len(new_lines) - 1)
        for operation, a, b, c, d in SequenceMatcher(None, old_lines, new_lines).get_opcodes():
            if operation in ("equal", "replace"):
                for old_index, new_index in zip(range(a, b), range(c, d)):
                    if old_index < len(separators) and new_index < len(endings):
                        endings[new_index] = separators[old_index]
        return "".join(line + (endings[index] if index < len(endings) else "")
                       for index, line in enumerate(new_lines))

    def save(self, text, path=None, *, force=False):
        target = Path(path).resolve() if path is not None else self.path
        if target is None:
            raise DocumentError("Choose a file name before saving.")
        if not force and self.path == target and self.fingerprint is not None:
            try:
                with target.open("rb") as stream:
                    current = stream.read(MAX_SOURCE_BYTES + 1)
            except FileNotFoundError:
                raise ExternalChange("This file was removed outside Studio. Choose Save As to preserve your work.") from None
            except OSError as error:
                raise DocumentError(f"Could not check the existing file: {error}") from None
            if digest(current) != self.fingerprint:
                raise ExternalChange("This file changed outside Studio. Save As keeps both versions, or explicitly choose Overwrite.")
        source = self.source_for(text)
        try:
            data = source.encode("utf-8")
        except UnicodeError as error:
            raise DocumentError(f"This text could not be saved as UTF-8: {error}") from None
        if self.bom:
            data = b"\xef\xbb\xbf" + data
        output = QSaveFile(str(target))
        output.setDirectWriteFallback(False)
        if not output.open(QIODevice.OpenModeFlag.WriteOnly):
            raise DocumentError(f"Could not save this file: {output.errorString()}")
        if output.write(data) != len(data):
            output.cancelWriting()
            raise DocumentError(f"Saving failed; the previous file was kept: {output.errorString()}")
        if not output.commit():
            raise DocumentError(f"Saving failed; the previous file was kept: {output.errorString()}")
        self.path, self.original, self.fingerprint = target, source, digest(data)
