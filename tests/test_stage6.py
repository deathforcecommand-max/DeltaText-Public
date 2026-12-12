import json
import importlib.util
import shutil
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from deltatext.cli import repl


ROOT = Path(__file__).resolve().parents[1]


class CommandLineTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.root = Path(self.directory.name)

    def command(self, *arguments, input=""):
        environment = dict(os.environ, PYTHONPATH=str(ROOT), PYTHONIOENCODING="utf-8")
        return subprocess.run([sys.executable, "-m", "deltatext", *map(str, arguments)],
                              input=input, text=True, encoding="utf-8", capture_output=True,
                              cwd=self.root, env=environment, timeout=10)

    def source(self, content):
        path = self.root / "test program.dt"
        path.write_text(content, encoding="utf-8")
        return path

    def test_all_shipped_examples_execute_with_expected_output(self):
        expected = json.loads((ROOT / "examples" / "expected.json").read_text(encoding="utf-8"))
        # Personal examples may coexist with the shipped reference fixtures.
        self.assertLessEqual(set(expected), {p.name for p in (ROOT / "examples").glob("*.dt")})
        for name, case in expected.items():
            with self.subTest(example=name):
                path = self.root / name
                path.write_bytes((ROOT / "examples" / name).read_bytes())
                shutil.copytree(ROOT/'examples'/'support', self.root/'support', dirs_exist_ok=True)
                if case.get('game2d') and not importlib.util.find_spec('PySide6'):
                    self.assertEqual(self.command('--check',path).returncode,0)
                    continue  # Desktop environment executes and renders these.
                result = self.command(path, input=case["input"])
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertEqual(result.stderr, "")
                self.assertEqual(result.stdout, case["output"])
                for filename, contents in case.get("files", {}).items():
                    self.assertEqual((self.root / filename).read_text(encoding="utf-8"), contents)

    def test_check_mode_has_no_side_effects(self):
        source = self.source("write text data end text to file text untouched.txt end text. print missing.")
        result = self.command("--check", source)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("Syntax OK", result.stdout)
        self.assertFalse((self.root / "untouched.txt").exists())

    def test_error_exit_codes_and_no_python_tracebacks(self):
        for code, message in [("prnit text hi end text.", "Did you mean print"),
                              ("print 1 divide 0.", "zero"), ("if true.", "missing an end if")]:
            with self.subTest(code=code):
                result = self.command(self.source(code))
                self.assertEqual(result.returncode, 1)
                self.assertIn(message, result.stderr)
                self.assertIn("Line 1", result.stderr)
                self.assertNotIn("Traceback", result.stderr)

    def test_missing_source_and_bad_encoding(self):
        for path in (self.root / "missing.dt", self.source("")):
            if path.exists():
                path.write_bytes(b"\xff")
            result = self.command(path)
            self.assertEqual(result.returncode, 1)
            self.assertIn("Could not read", result.stderr)

    def test_utf8_bom_and_source_relative_file_paths(self):
        folder = self.root / "folder with spaces"
        folder.mkdir()
        path = folder / "unicode.dt"
        path.write_text("write text 世界 end text to file text result.txt end text.", encoding="utf-8-sig")
        result = self.command(path)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual((folder / "result.txt").read_text(encoding="utf-8"), "世界")
        self.assertFalse((self.root / "result.txt").exists())

    def test_help_version_and_bad_options(self):
        from deltatext import __version__
        self.assertIn("DeltaText " + __version__, self.command("--version").stdout)
        self.assertEqual(self.command("--help").returncode, 0)
        for arguments in [("--max-steps", "0"), ("--max-steps", "hello"), ("--check",)]:
            with self.subTest(arguments=arguments):
                self.assertEqual(self.command(*arguments).returncode, 2)

    def test_cli_execution_limit(self):
        result = self.command("--max-steps", 10, self.source("while true. end while."))
        self.assertEqual(result.returncode, 1)
        self.assertIn("10 step limit", result.stderr)

    def test_piped_interactive_console(self):
        result = self.command(input="set score to 3.\nrepeat 2 times.\nprint score.\nend repeat.\n:quit\n")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("3\n3\n", result.stdout)


class InteractiveConsoleTests(unittest.TestCase):
    def console(self, lines):
        entries = iter(lines)
        output, errors, prompts = [], [], []
        def read(prompt):
            prompts.append(prompt)
            try:
                entry = next(entries)
            except StopIteration:
                raise EOFError from None
            if isinstance(entry, BaseException):
                raise entry
            return entry
        status = repl(input_fn=read, output_fn=output.append, error_fn=errors.append)
        return status, output[1:], errors, prompts

    def test_multiline_text_blocks_and_expressions(self):
        status, output, errors, prompts = self.console([
            "set total to 1 plus", "2.", "if total is 3.", "print text first", "second end text.", "end", "if.", ":quit"])
        self.assertEqual(status, 0)
        self.assertEqual(output, ["first\nsecond"])
        self.assertEqual(errors, [])
        self.assertIn("... ", prompts)

    def test_runtime_and_syntax_errors_recover(self):
        status, output, errors, _ = self.console(["set value to 1.", "prnit text wrong end text.",
                                                "print missing.", "print value.", ":quit"])
        self.assertEqual((status, output), (0, ["1"]))
        self.assertEqual(len(errors), 2)

    def test_reset_help_abort_and_cancel(self):
        status, output, errors, _ = self.console([":help", "set value to 1.", ":reset", "print value.",
                                                "if true.", ":abort", KeyboardInterrupt(), "print text ready end text."])
        self.assertEqual(status, 0)
        self.assertIn("Variables cleared.", output)
        self.assertIn("Pending instruction discarded.", output)
        self.assertIn("Instruction cancelled.", output)
        self.assertEqual(output[-1], "ready")
        self.assertEqual(len(errors), 1)

    def test_eof_with_unfinished_code_reports_error(self):
        status, _, errors, _ = self.console(["while true."])
        self.assertEqual(status, 1)
        self.assertIn("missing an end while", errors[0])

    def test_ask_reads_the_next_line_as_data(self):
        status, output, errors, _ = self.console(["ask text Name? end text, store in name.", "Marcus", "print name.", ":quit"])
        self.assertEqual((status, output, errors), (0, ["Marcus"], []))


if __name__ == "__main__":
    unittest.main()
