"""Desired behavior for the four issues in docs/code-review.md.

These are ordinary failing regression tests, not expected-failure decorators.
Keep them separate from the original suite until the proposed fixes are approved.
"""

import gc
import os
import subprocess
import sys
import tempfile
import unittest
import weakref
from decimal import Context, Decimal, DefaultContext, ROUND_DOWN, localcontext
from pathlib import Path
from unittest.mock import patch

from deltatext.cli import repl
from deltatext.compiler import compile_source
from deltatext.runtime import Interpreter


ROOT = Path(__file__).resolve().parents[1]


class KnownBugRegressionTests(unittest.TestCase):
    def test_r1_decimal_rounding_does_not_follow_host_defaults(self):
        previous = DefaultContext.rounding
        try:
            DefaultContext.rounding = ROUND_DOWN
            output = []
            Interpreter(output_fn=output.append).run("print 2 divide 3.", "rounding.dt")
            self.assertEqual(output, ["0.6666666666666666666666666667"],
                             "DeltaText promises round-half-even regardless of the host's defaults.")
        finally:
            DefaultContext.rounding = previous

    def test_r2_large_integer_prints_under_supported_python_limit(self):
        number = "9" * 200
        with localcontext(Context(prec=1000)):
            expected = format(Decimal(number) ** 4, "f") + "\n"
        with tempfile.TemporaryDirectory() as folder:
            source = Path(folder) / "integer.dt"
            source.write_text("print " + " multiply ".join([number] * 4) + ".", encoding="utf-8")
            environment = dict(os.environ, PYTHONPATH=str(ROOT), PYTHONINTMAXSTRDIGITS="640",
                               PYTHONIOENCODING="utf-8")
            result = subprocess.run([sys.executable, "-m", "deltatext", str(source)],
                                    capture_output=True, text=True, encoding="utf-8",
                                    cwd=folder, env=environment, timeout=10)
        self.assertEqual(result.returncode, 0,
                         "An allowed 800-digit result crashed instead of printing:\n" + result.stderr)
        self.assertEqual(result.stdout, expected)
        self.assertNotIn("Traceback", result.stderr)

    def test_r3_console_releases_last_program_after_reset(self):
        references = []
        retained_at_prompts = []
        entries = iter(["set payload to text " + "x" * 1_000_000 + " end text.", ":reset", ":quit"])

        def tracked_compile(source, filename):
            program = compile_source(source, filename)
            references.extend(weakref.ref(node) for node in program)
            return program

        def read(prompt):
            gc.collect()
            retained_at_prompts.append(sum(reference() is not None for reference in references))
            return next(entries)

        with patch("deltatext.cli.compile_source", tracked_compile):
            repl(input_fn=read, output_fn=lambda line: None)
        self.assertEqual(retained_at_prompts[-1], 0,
                         "The previous AST still holds the large literal after :reset cleared its variable.")

    def test_r4_console_recovers_from_ctrl_c_during_parsing(self):
        entries = iter(["set saved to 42.", "print 1.", "print saved.", ":quit"])
        output, errors = [], []
        calls = 0

        def interrupted_compile(source, filename):
            nonlocal calls
            calls += 1
            if calls == 2:
                raise KeyboardInterrupt
            return compile_source(source, filename)

        with patch("deltatext.cli.compile_source", interrupted_compile):
            try:
                status = repl(input_fn=lambda prompt: next(entries), output_fn=output.append,
                              error_fn=errors.append)
            except KeyboardInterrupt:
                self.fail("Ctrl+C escaped the console while parsing instead of cancelling the submission.")
        self.assertEqual(status, 0)
        self.assertIn("42", output)
        self.assertEqual(errors, [])


if __name__ == "__main__":
    unittest.main()
