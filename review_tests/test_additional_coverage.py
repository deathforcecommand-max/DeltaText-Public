"""Broader audit coverage without changing the interpreter or its syntax."""

import ast
import gc
import os
import random
import re
import subprocess
import sys
import tempfile
import tomllib
import unittest
import weakref
from pathlib import Path
from unittest.mock import MagicMock, patch

from deltatext.cli import repl
from deltatext.compiler import compile_source
from deltatext.errors import DeltaTextError
from deltatext.lexer import Lexer
from deltatext.parser import RESERVED
from deltatext.runtime import Interpreter


ROOT = Path(__file__).resolve().parents[1]


class AuditTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.root = Path(self.directory.name)
        self.output = []
        self.engine = Interpreter(base_directory=self.root, output_fn=self.output.append, max_steps=20_000)

    def run_source(self, source):
        return self.engine.run(source, "audit.dt")

    def cli(self, source, *, input="", **environment_overrides):
        path = self.root / "source with spaces.dt"
        path.write_bytes(source.encode("utf-8"))
        environment = dict(os.environ, PYTHONPATH=str(ROOT), PYTHONIOENCODING="utf-8")
        environment.update(environment_overrides)
        return subprocess.run([sys.executable, "-m", "deltatext", str(path)], cwd=self.root,
                              input=input, capture_output=True, text=True, encoding="utf-8",
                              env=environment, timeout=10)

    def test_every_python_file_parses_and_package_metadata_is_consistent(self):
        for folder in ("deltatext", "tests", "review_tests"):
            for path in (ROOT / folder).rglob("*.py"):
                with self.subTest(path=path.relative_to(ROOT).as_posix()):
                    ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
        metadata = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))
        from deltatext import __version__
        self.assertEqual(metadata["project"]["version"], __version__)
        self.assertEqual(metadata["project"]["dependencies"], [])

    def test_crlf_unicode_multiline_text_and_locations(self):
        self.run_source("PrInT TeXt alpha,\r\n世界. #! end text.\r\nset health to 1.\r\nprint health.")
        self.assertEqual(self.output, ["alpha,\r\n世界. #!", "1"])
        with self.assertRaises(DeltaTextError) as caught:
            self.run_source("#! comment\r\nprint text hello end text.\r\nprint @.")
        self.assertEqual((caught.exception.line, caught.exception.column), (3, 7))

    def test_text_word_boundaries(self):
        self.run_source("print text weekend texture, friend.text. ending end text.")
        self.assertEqual(self.output, ["weekend texture, friend.text. ending"])

    def test_escaped_text_round_trips_varied_content(self):
        randomizer = random.Random(4089)
        pieces = ["end", "END", "text", "weekend", "friend", "#!", ".", ",", "\r\n", "\t", "世界"]
        pattern = re.compile(r"(?<![A-Za-z0-9_])end(?![A-Za-z0-9_])", re.IGNORECASE)
        for index in range(100):
            value = " ".join(randomizer.choices(pieces, k=randomizer.randrange(1, 15)))
            escaped = pattern.sub(lambda match: "end " + match.group(), value)
            with self.subTest(index=index):
                self.output.clear()
                self.run_source(f"print text {escaped} end text.")
                self.assertEqual(self.output, [value])

    def test_every_reserved_word_is_rejected_as_a_variable_name(self):
        for name in RESERVED:
            with self.subTest(name=name), self.assertRaises(DeltaTextError):
                self.run_source(f"set {name.upper()} to 1.")
        self.assertEqual(self.engine.scope.bindings, {})

    def test_truncated_programs_never_leak_python_exceptions(self):
        source = ("set health to 3. if health is not 0. repeat 2 times. "
                  "let health to health minus 1. end repeat. "
                  "else if false. print unknown. else. print null. end if. print health.")
        for length in range(len(source) + 1):
            engine = Interpreter(base_directory=self.root, output_fn=lambda line: None, max_steps=50)
            with self.subTest(length=length):
                try:
                    engine.run(source[:length], "truncated.dt")
                except DeltaTextError:
                    pass

    def test_deterministic_character_fuzz_never_leaks_python_exceptions(self):
        randomizer = random.Random(20261204)
        alphabet = "abcXYZ019.,=!# \n\r\t@+-_" + chr(0x1f600)
        for index in range(1000):
            source = "".join(randomizer.choices(alphabet, k=randomizer.randrange(0, 150)))
            with self.subTest(index=index):
                try:
                    self.run_source(source)
                except DeltaTextError:
                    pass

    def test_maximum_documented_depths_work_together(self):
        self.run_source("if true. " * 64 + "print " + "plus " * 127 + "1. " + "end if. " * 64)
        self.assertEqual(self.output, ["1"])
        for source in ("if true. " * 65 + "end if. " * 65,
                       "print " + "plus " * 128 + "1."):
            with self.subTest(source=source[:25]), self.assertRaises(DeltaTextError):
                self.run_source(source)

    def test_generated_nested_conditions_match_selected_branches(self):
        randomizer = random.Random(412)

        def tree(depth):
            if depth == 0:
                label = str(randomizer.randrange(1000))
                return f"print text {label} end text.", [label]
            first, second = randomizer.choice((True, False)), randomizer.choice((True, False))
            a, expected_a = tree(depth - 1)
            b, expected_b = tree(depth - 1)
            c, expected_c = tree(depth - 1)
            code = f"if {str(first).lower()}. {a} else if {str(second).lower()}. {b} else. {c} end if."
            return code, expected_a if first else expected_b if second else expected_c

        for index in range(40):
            source, expected = tree(4)
            self.output.clear()
            with self.subTest(index=index):
                self.run_source(source)
                self.assertEqual(self.output, expected)

    def test_first_matching_branch_skips_later_conditions_and_otherwise(self):
        self.run_source("if true. print 1. else if unknown. print 2. else. print 3. end if. if false. print unknown. end if.")
        self.assertEqual(self.output, ["1"])

    def test_all_aliases_with_cross_type_equality(self):
        cases = [("1", "1.0", True), ("1", "text 1 end text", False),
                 ("true", "1", False), ("false", "0", False), ("null", "null", True),
                 ("null", "false", False), ("text A end text", "text a end text", False),
                 ("minus 1", "minus 1.0", True)]
        for left, right, equal in cases:
            for phrase in ("is", "equals", "==", "is not", "!="):
                expected = equal if phrase in ("is", "equals", "==") else not equal
                self.output.clear()
                with self.subTest(left=left, phrase=phrase, right=right):
                    self.run_source(f"print {left} {phrase} {right}.")
                    self.assertEqual(self.output, [str(expected).lower()])

    def test_set_and_let_can_change_types_and_preserve_old_value_on_error(self):
        self.run_source("set value to 1. let value to text changed end text. set value to null. let value to true.")
        self.assertIs(self.engine.scope.lookup("value").value, True)
        with self.assertRaises(DeltaTextError):
            self.run_source("set value to 1 divide 0.")
        self.assertIs(self.engine.scope.lookup("value").value, True)
        self.assertFalse(self.engine.scope.lookup("value").permanent)

    def test_permanent_aliases_block_assignment_input_and_read_in_nested_code(self):
        for declaration in ("pset", "plet"):
            for operation in ("set fixed to unknown.", "let fixed to 2.", "pset fixed to 2.",
                              "plet fixed to 2.", "ask text Change? end text, store in fixed.",
                              "read file text missing.txt end text, store in fixed."):
                with self.subTest(declaration=declaration, operation=operation):
                    reader = MagicMock(side_effect=AssertionError("Input should not be requested"))
                    engine = Interpreter(base_directory=self.root, input_fn=reader)
                    engine.run(f"{declaration} fixed to 1.")
                    with patch.object(engine.files, "perform", side_effect=AssertionError("File should not be opened")):
                        with self.assertRaisesRegex(DeltaTextError, "permanent"):
                            engine.run(f"if true. repeat 1 times. {operation} end repeat. end if.")
                    self.assertEqual(engine.scope.lookup("fixed").value, 1)
                    reader.assert_not_called()

    def test_decimal_rounding_signs_and_associativity(self):
        self.run_source("print 1 divide 8, minus 7 divide 2, 8 divide 2 multiply 2, 10 divide 6.")
        self.assertEqual(self.output, ["0.125 -3.5 8 1.666666666666666666666666667"])

    def test_decimal_exponent_boundaries_and_errors(self):
        power = "1" + "0" * 250
        self.run_source("set large to 1.0 " + f"multiply {power} " * 4 + ".")
        self.assertEqual(self.engine.scope.lookup("large").value.adjusted(), 1000)
        with self.assertRaisesRegex(DeltaTextError, "too large or too small"):
            self.run_source("set large to large multiply 10.")
        self.run_source("set small to 1.0 " + f"divide {power} " * 4 + ".")
        self.assertEqual(self.engine.scope.lookup("small").value.adjusted(), -1000)
        with self.assertRaisesRegex(DeltaTextError, "too large or too small"):
            self.run_source("set small to small divide 10.")

    def test_mixed_nested_loops_and_shared_scope(self):
        self.run_source("set running to true. " + "if true. repeat 1 times. while running. " * 12 +
                        "set running to false. print text once end text. " + "end while. end repeat. end if. " * 12)
        self.assertEqual(self.output, ["once"])
        self.assertIs(self.engine.scope.lookup("running").value, False)

    def test_precise_execution_budget_and_location(self):
        Interpreter(output_fn=lambda line: None, max_steps=1).run("print 1.")
        Interpreter(max_steps=1).run("repeat 0 times. end repeat.")
        with self.assertRaisesRegex(DeltaTextError, "step limit") as caught:
            Interpreter(max_steps=5).run("#! comment\nwhile true. end while.", "bounded.dt")
        self.assertEqual((caught.exception.filename, caught.exception.line), ("bounded.dt", 2))

    def test_invalid_function_spellings_and_top_level_return_have_no_side_effects(self):
        for source in ("define function greet with name. print name. end function.",
                       "call greet with text Marcus end text.", "return 1."):
            self.output.clear()
            with self.subTest(source=source), self.assertRaises(DeltaTextError):
                self.run_source("print text should not run end text. " + source)
            self.assertEqual(self.output, [])

    def test_windows_unicode_paths_spaces_and_backslashes(self):
        folder = self.root / "folder with spaces"
        folder.mkdir()
        path = folder / "数据.txt"
        self.run_source(f"write text Windows text end text to file text {path} end text. "
                        f"read file text {path} end text, store in contents.")
        self.assertEqual(self.engine.scope.lookup("contents").value, "Windows text")
        self.assertEqual(path.read_bytes(), b"Windows text")

    @unittest.skipUnless(os.name == "nt", "Windows path spelling")
    def test_windows_invalid_filename_is_a_language_error(self):
        with self.assertRaises(DeltaTextError) as caught:
            self.run_source("create file text bad<filename>.txt end text.")
        self.assertEqual(caught.exception.filename, "audit.dt")

    def test_permission_errors_keep_source_location(self):
        for instruction in ("create file text blocked.txt end text.",
                            "write text x end text to file text blocked.txt end text.",
                            "append text x end text to file text blocked.txt end text.",
                            "read file text blocked.txt end text, store in result."):
            with self.subTest(instruction=instruction), patch("pathlib.Path.open", side_effect=PermissionError(13, "denied")):
                with self.assertRaisesRegex(DeltaTextError, "Permission was denied") as caught:
                    self.run_source("#! first line\n" + instruction)
            self.assertEqual(caught.exception.line, 2)

    def test_bad_output_encoding_does_not_truncate_existing_file(self):
        path = self.root / "keep.txt"
        path.write_bytes(b"original")
        with self.assertRaisesRegex(DeltaTextError, "UTF-8"):
            self.run_source("write text invalid " + chr(0xd800) + " end text to file text keep.txt end text.")
        self.assertEqual(path.read_bytes(), b"original")

    def test_file_handle_closes_after_write_failure(self):
        stream = MagicMock()
        stream.write.side_effect = OSError(28, "disk full")
        manager = MagicMock()
        manager.__enter__.return_value = stream
        with patch("pathlib.Path.open", return_value=manager):
            with self.assertRaisesRegex(DeltaTextError, "disk full"):
                self.run_source("write text data end text to file text data.txt end text.")
        manager.__exit__.assert_called_once()

    def test_file_handles_close_after_many_reads_and_writes(self):
        for _ in range(100):
            self.run_source("write text x end text to file text reused.txt end text. read file text reused.txt end text, store in contents.")
        # Windows refuses to rename a normal file while an ordinary Python file
        # handle remains open, so this also exercises real handle release.
        source, destination = self.root / "reused.txt", self.root / "renamed.txt"
        source.rename(destination)
        self.assertEqual(destination.read_bytes(), b"x")

    def test_runtime_failure_preserves_earlier_effects_and_stops_later_ones(self):
        with self.assertRaisesRegex(DeltaTextError, "zero"):
            self.run_source("set score to 1. write text saved end text to file text state.txt end text. "
                            "print 1 divide 0. let score to 2. append text bad end text to file text state.txt end text.")
        self.assertEqual(self.engine.scope.lookup("score").value, 1)
        self.assertEqual((self.root / "state.txt").read_bytes(), b"saved")

    def test_empty_file_and_replacement_with_empty_text(self):
        self.run_source("create file text empty.txt end text. read file text empty.txt end text, store in value.")
        self.assertEqual(self.engine.scope.lookup("value").value, "")
        self.run_source("write text full end text to file text empty.txt end text. write text end text to file text empty.txt end text.")
        self.assertEqual((self.root / "empty.txt").read_bytes(), b"")

    def test_non_console_execution_does_not_retain_old_asts(self):
        references = []
        for _ in range(100):
            program = compile_source("set value to text " + "x" * 10_000 + " end text.")
            references.append(weakref.ref(program[0]))
            self.engine.execute_program(program)
            del program
        gc.collect()
        self.assertFalse(any(reference() is not None for reference in references))
        self.assertEqual(len(self.engine.scope.bindings), 1)

    def test_large_flat_program_runs_within_budget(self):
        self.run_source("set count to 0. " + "let count to count plus 1. " * 5000 + "print count.")
        self.assertEqual(self.output, ["5000"])

    def test_ascii_console_error_encoding_has_no_traceback(self):
        result = self.cli("print " + chr(0x1f600) + ".", PYTHONIOENCODING="ascii:strict")
        self.assertEqual(result.returncode, 1)
        self.assertIn("DeltaText Error", result.stderr)
        self.assertNotIn("Traceback", result.stderr)

    def test_console_cancel_during_execution_recovers(self):
        entries = iter(["ask text Name? end text, store in name.", KeyboardInterrupt(), "print 1.", ":quit"])
        output = []

        def read(prompt):
            entry = next(entries)
            if isinstance(entry, BaseException):
                raise entry
            return entry

        status = repl(input_fn=read, output_fn=output.append)
        self.assertEqual(status, 0)
        self.assertIn("Execution cancelled.", output)
        self.assertIn("1", output)


if __name__ == "__main__":
    unittest.main()
