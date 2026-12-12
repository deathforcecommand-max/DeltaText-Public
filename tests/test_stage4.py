import unittest

from deltatext.errors import DeltaTextError
from deltatext.runtime import Interpreter


class LoopTests(unittest.TestCase):
    def output(self, source, **options):
        lines = []
        Interpreter(output_fn=lines.append, **options).run(source, "loops.dt")
        return lines

    def test_repeat_and_zero_iterations(self):
        self.assertEqual(self.output("repeat 3 times. print text Hello end text. end repeat. repeat 0 times. print missing. end repeat."),
                         ["Hello"] * 3)

    def test_repeat_count_is_evaluated_once(self):
        self.assertEqual(self.output("set count to 3. repeat count times. print count. set count to 0. end repeat."), ["3", "0", "0"])

    def test_while_reevaluates_condition(self):
        self.assertEqual(self.output("set health to 30. while health is greater than 0. set health to health minus 10. print health. end while."),
                         ["20", "10", "0"])

    def test_mixed_nested_loops_and_conditions(self):
        source = """set total to 0.
        repeat 2 times.
            set index to 0.
            while index is less than 3.
                if index is not 1. set total to total plus 1. end if.
                set index to index plus 1.
            end while.
        end repeat.
        print total."""
        self.assertEqual(self.output(source), ["4"])

    def test_while_false_skips_body(self):
        self.assertEqual(self.output("while false. print missing. end while."), [])

    def test_invalid_repeat_counts(self):
        for count in ("minus 1", "2.5", "2.0", "true", "text 3 end text", "null"):
            with self.subTest(count=count), self.assertRaisesRegex(DeltaTextError, "nonnegative integer"):
                self.output(f"repeat {count} times. end repeat.")

    def test_missing_and_mismatched_endings(self):
        for source, message in [("repeat 2 times.", "missing an end repeat"),
                                 ("while true.", "missing an end while"),
                                 ("repeat 2 times. end while.", "needs end repeat"),
                                 ("while false. else. end while.", "needs end while")]:
            with self.subTest(source=source), self.assertRaisesRegex(DeltaTextError, message):
                self.output(source)

    def test_empty_and_nonempty_infinite_loops_are_bounded(self):
        for source in ("while true. end while.", "while true. set value to 1. end while.",
                       "repeat 1000000000000000 times. end repeat."):
            with self.subTest(source=source), self.assertRaisesRegex(DeltaTextError, "step limit") as caught:
                self.output(source, max_steps=20)
            self.assertEqual(caught.exception.filename, "loops.dt")

    def test_constant_protection_inside_loop(self):
        with self.assertRaisesRegex(DeltaTextError, "permanent"):
            self.output("plet value to 1. repeat 2 times. let value to 2. end repeat.")

    def test_limits_reset_between_runs_and_variables_persist(self):
        engine = Interpreter(max_steps=3)
        engine.run("set value to 1.")
        engine.run("let value to value plus 1.")
        self.assertEqual(engine.scope.lookup("value").value, 2)
        self.assertEqual(engine.steps, 1)

    def test_invalid_limit_configuration(self):
        for limit in (0, -1, True, 1.5):
            with self.subTest(limit=limit), self.assertRaises(ValueError):
                Interpreter(max_steps=limit)


if __name__ == "__main__":
    unittest.main()
