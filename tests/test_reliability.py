import operator
import random
import unittest
from decimal import ROUND_DOWN, localcontext

from deltatext.errors import DeltaTextError
from deltatext.runtime import Interpreter


class ReliabilityTests(unittest.TestCase):
    def output(self, source):
        lines = []
        Interpreter(output_fn=lines.append, max_steps=100).run(source, "reliability.dt")
        return lines

    def test_decimal_results_do_not_depend_on_embedding_python_context(self):
        with localcontext() as context:
            context.prec = 2
            context.rounding = ROUND_DOWN
            self.assertEqual(self.output("print 1 divide 3, 12.5 plus 0.05."),
                             ["0.3333333333333333333333333333 12.55"])

    def test_unary_minus_preserves_all_literal_digits(self):
        value = "123456789012345678901234567890.12345"
        self.assertEqual(self.output(f"print minus {value}, plus {value}."), [f"-{value} {value}"])

    def test_deep_expressions_have_correct_source_locations(self):
        for expression in ("not " * 2000 + "true", "minus " * 2000 + "1", " plus ".join(["1"] * 2000)):
            with self.subTest(prefix=expression[:20]), self.assertRaisesRegex(DeltaTextError, "128 levels") as caught:
                self.output(f"#! line one\nprint {expression}.")
            self.assertEqual(caught.exception.line, 2)

    def test_constant_target_is_checked_before_the_new_value(self):
        with self.assertRaisesRegex(DeltaTextError, "permanent"):
            self.output("pset value to 1. set value to unknown divide 0.")

    def test_many_arithmetic_expressions_against_independent_results(self):
        randomizer = random.Random(4089)
        for _ in range(100):
            a, b, c = [randomizer.randrange(100) for _ in range(3)]
            self.assertEqual(self.output(f"print {a} plus {b} multiply {c}."), [str(a + b * c)])
            self.assertEqual(self.output(f"print {a} minus {b} minus {c}."), [str(a - b - c)])

    def test_comparison_boundaries(self):
        operators = {"is greater than": operator.gt, "is less than": operator.lt,
                     "is greater than or equal to": operator.ge, "is less than or equal to": operator.le}
        for phrase, compare in operators.items():
            for a, b in ((0, 0), (1, 0), (0, 1)):
                with self.subTest(phrase=phrase, a=a, b=b):
                    self.assertEqual(self.output(f"print {a} {phrase} {b}."), [str(compare(a, b)).lower()])

    def test_deterministic_malformed_input_never_leaks_host_exceptions(self):
        randomizer = random.Random(100)
        tokens = "print set let pset ask store if else end repeat times while plus minus divide multiply is not and or true false null 1 0 . , == != text end text".split()
        for index in range(500):
            source = " ".join(randomizer.choices(tokens, k=randomizer.randrange(1, 30)))
            with self.subTest(index=index):
                try:
                    self.output(source)
                except DeltaTextError:
                    pass

    def test_python_looking_text_stays_literal_and_python_syntax_is_rejected(self):
        payload = "__import__('os').system('echo executed')"
        self.assertEqual(self.output(f"print text {payload} end text."), [payload])
        with self.assertRaises(DeltaTextError):
            self.output(payload)

    def test_text_can_end_with_end_and_contain_repeated_end_words(self):
        self.assertEqual(self.output("print text the end end end text, text end end end end end text, text end end text end text."),
                         ["the end end end end text"])


if __name__ == "__main__":
    unittest.main()
