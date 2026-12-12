import unittest

from deltatext.errors import DeltaTextError
from deltatext.runtime import Interpreter


class ComparisonsAndConditionsTests(unittest.TestCase):
    def output(self, source):
        lines = []
        Interpreter(output_fn=lines.append).run(source, "conditions.dt")
        return lines

    def test_all_equality_aliases(self):
        for operator in ("is", "equals", "==", "IS", "EQUALS"):
            with self.subTest(operator=operator):
                self.assertEqual(self.output(f"print 100 {operator} 100.0, text a end text {operator} text a end text."), ["true true"])
        for operator in ("is not", "!=", "IS NOT"):
            with self.subTest(operator=operator):
                self.assertEqual(self.output(f"print 75 {operator} 100."), ["true"])

    def test_all_ordering_comparisons(self):
        cases = [("greater than", 3, 2, True), ("less than", 2, 3, True),
                 ("greater than or equal to", 2, 2, True), ("less than or equal to", 2, 2, True),
                 ("greater than", 2, 2, False), ("less than", 3, 2, False),
                 ("greater than or equal to", 1, 2, False), ("less than or equal to", 3, 2, False)]
        for operator, left, right, expected in cases:
            with self.subTest(operator=operator, left=left):
                self.assertEqual(self.output(f"print {left} is {operator} {right}."), [str(expected).lower()])

    def test_no_python_boolean_numeric_equality_or_implicit_conversion(self):
        self.assertEqual(self.output("print true is 1, false is 0, null is null, null != false, text 1 end text is 1."),
                         ["false false true true false"])

    def test_precedence_and_short_circuit(self):
        self.assertEqual(self.output("print 2 plus 3 multiply 4 is 14 and not 5 is 6 or false. print true or missing, false and missing."),
                         ["true", "true false"])
        self.assertEqual(self.output("print not false and false or true, not not true."), ["true true"])

    def test_all_conditional_paths_and_nested_blocks(self):
        for number, expected in [(1, "one"), (2, "two"), (3, "other")]:
            source = f"""set answer to {number}.
            if answer is 1.
                if true. print text one end text. else. print text wrong end text. end if.
            else if answer == 2. print text two end text.
            else. print text other end text. end if."""
            with self.subTest(number=number):
                self.assertEqual(self.output(source), [expected])

    def test_indentation_is_optional_and_scope_is_shared(self):
        self.assertEqual(self.output("if false. print missing. else if true. set score to 10. end if. print score."), ["10"])

    def test_strict_boolean_conditions_and_logical_operands(self):
        for source in ("if 1. end if.", "print true and 1.", "print false or null.", "print not 1."):
            with self.subTest(source=source), self.assertRaisesRegex(DeltaTextError, "true or false"):
                self.output(source)

    def test_missing_mismatched_and_extra_endings(self):
        cases = [("if true. print text hi end text.", "missing an end if"),
                 ("if true. end while.", "needs end if"), ("end if.", "Unexpected end"),
                 ("else.", "Unexpected else"), ("if true. else. else. end if.", "needs end if")]
        for source, message in cases:
            with self.subTest(source=source), self.assertRaisesRegex(DeltaTextError, message):
                self.output(source)

    def test_invalid_comparisons_and_chains(self):
        for source in ("print 1 is 1 is 1.", "print 1 is greater 2.",
                       "print 1 is less than or equal 2.", "print text a end text is less than text b end text."):
            with self.subTest(source=source), self.assertRaises(DeltaTextError):
                self.output(source)

    def test_syntax_errors_in_unselected_branch_are_detected(self):
        with self.assertRaisesRegex(DeltaTextError, "Unknown instruction"):
            self.output("if false. prnit text hidden end text. end if.")

    def test_deep_nesting_is_a_language_error(self):
        with self.assertRaisesRegex(DeltaTextError, "64 levels"):
            self.output("if true. " * 65 + "end if. " * 65)


if __name__ == "__main__":
    unittest.main()
