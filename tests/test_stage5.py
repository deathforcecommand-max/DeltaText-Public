import tempfile
import unittest
from pathlib import Path

from deltatext.errors import DeltaTextError
from deltatext.runtime import Interpreter


class FileTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.root = Path(self.directory.name)
        self.lines = []
        self.engine = Interpreter(base_directory=self.root, output_fn=self.lines.append)

    def run_source(self, source):
        return self.engine.run(source, "files.dt")

    def test_specification_example_and_exact_append(self):
        self.run_source("""create file text database.txt end text.
        write text Welcome to the database end text
        to file text database.txt end text.
        append text New information end text
        to file text database.txt end text.
        read file text database.txt end text, store in contents.
        print contents.""")
        self.assertEqual(self.lines, ["Welcome to the databaseNew information"])
        self.assertEqual((self.root / "database.txt").read_text(), self.lines[0])

    def test_write_replaces_and_append_creates(self):
        self.run_source("append text old data end text to file text data.txt end text. write text new end text to file text data.txt end text.")
        self.assertEqual((self.root / "data.txt").read_text(), "new")

    def test_create_does_not_overwrite(self):
        self.run_source("write text keep end text to file text data.txt end text.")
        with self.assertRaisesRegex(DeltaTextError, "already exists"):
            self.run_source("create file text data.txt end text.")
        self.assertEqual((self.root / "data.txt").read_text(), "keep")

    def test_utf8_multiline_punctuation_and_windows_newlines(self):
        content = "Hello, 世界.\r\n#! literal\nend text"
        literal = content.replace("end text", "end end text")
        self.run_source(f"write text {literal} end text to file text unicode.txt end text. read file text unicode.txt end text, store in value.")
        self.assertEqual(self.engine.scope.lookup("value").value, content)
        self.assertEqual((self.root / "unicode.txt").read_bytes(), content.encode("utf-8"))

    def test_paths_and_content_can_be_variables(self):
        self.run_source("set path to text saved.txt end text. set body to text data end text. write body to file path. read file path, store in result. print result.")
        self.assertEqual(self.lines, ["data"])

    def test_absolute_path(self):
        path = self.root / "absolute.txt"
        self.run_source(f"write text absolute end text to file text {path} end text.")
        self.assertEqual(path.read_text(), "absolute")

    def test_missing_file_parent_and_directory_errors_have_locations(self):
        for source in ("read file text missing.txt end text, store in value.",
                       "write text x end text to file text missing/data.txt end text.",
                       "read file text . end text, store in value."):
            with self.subTest(source=source), self.assertRaises(DeltaTextError) as caught:
                self.run_source(source)
            self.assertEqual(caught.exception.filename, "files.dt")
            self.assertEqual(caught.exception.line, 1)

    def test_invalid_utf8_is_a_language_error(self):
        (self.root / "binary.txt").write_bytes(b"\xff\xfe")
        with self.assertRaisesRegex(DeltaTextError, "UTF-8"):
            self.run_source("read file text binary.txt end text, store in value.")

    def test_bad_types_and_invalid_paths(self):
        for source, message in [("create file 123.", "path must be text"),
                                 ("write true to file text data.txt end text.", "contents must be text"),
                                 ("create file text end text.", "cannot be empty"),
                                 ("read file text bad\0path end text, store in value.", "null character")]:
            with self.subTest(source=source), self.assertRaisesRegex(DeltaTextError, message):
                self.run_source(source)

    def test_read_does_not_change_constant(self):
        self.run_source("pset contents to text keep end text.")
        with self.assertRaisesRegex(DeltaTextError, "permanent"):
            self.run_source("read file text missing.txt end text, store in contents.")
        self.assertEqual(self.engine.scope.lookup("contents").value, "keep")

    def test_parse_errors_prevent_file_changes(self):
        with self.assertRaises(DeltaTextError):
            self.run_source("write text data end text to file text data.txt end text. invalid.")
        self.assertFalse((self.root / "data.txt").exists())


if __name__ == "__main__":
    unittest.main()
