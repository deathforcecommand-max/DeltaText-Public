import unittest
from decimal import Decimal

from deltatext.errors import DeltaTextError
from deltatext.runtime import Interpreter


class VariablesArithmeticInputTests(unittest.TestCase):
    def run_source(self, source, input_fn=lambda prompt: "Marcus"):
        lines = []
        engine = Interpreter(output_fn=lines.append, input_fn=input_fn).run(source)
        return lines, engine

    def test_mutable_aliases_and_case_sensitive_names(self):
        lines, _ = self.run_source("SET health to 100. LET health to 80. set Health to 5. print health, Health.")
        self.assertEqual(lines, ["80 5"])

    def test_all_constant_aliases_reject_all_reassignments(self):
        for declaration in ("pset", "plet"):
            for update in ("set", "let", "pset", "plet"):
                with self.subTest(declaration=declaration, update=update):
                    engine = Interpreter()
                    engine.run(f"{declaration} year to 4089.")
                    with self.assertRaisesRegex(DeltaTextError, "permanent"):
                        engine.run(f"{update} year to 4090.")
                    self.assertEqual(engine.scope.lookup("year").value, 4089)

    def test_permanent_cannot_replace_mutable(self):
        with self.assertRaisesRegex(DeltaTextError, "already exists"):
            self.run_source("set year to 4089. plet year to 4090.")

    def test_arithmetic_precedence_associativity_and_unary(self):
        lines, _ = self.run_source("print 2 plus 3 multiply 4, 20 minus 3 minus 2, 24 divide 3 divide 2, minus 5 multiply minus 2.")
        self.assertEqual(lines, ["14 15 4 10"])

    def test_specification_arithmetic_example(self):
        lines, _ = self.run_source("set number to 10. set number to number plus 5. set number to number minus 2. set number to number multiply 3. set number to number divide 2. print number.")
        self.assertEqual(lines, ["19.5"])

    def test_types_and_exact_decimal_addition(self):
        lines, engine = self.run_source("set value to 0.1 plus 0.2. print value, true, false, null, 12.500.")
        self.assertEqual(lines, ["0.3 true false null 12.5"])
        self.assertEqual(engine.scope.lookup("value").value, Decimal("0.3"))

    def test_input_is_text_and_prompt_is_preserved(self):
        prompts = []
        def read(prompt):
            prompts.append(prompt)
            return "Marcus"
        lines, _ = self.run_source("ask text What is your name? end text, store in name. print text Hello end text, name.", read)
        self.assertEqual(prompts, ["What is your name?"])
        self.assertEqual(lines, ["Hello Marcus"])

    def test_input_constant_is_rejected_before_prompt(self):
        prompts = []
        with self.assertRaisesRegex(DeltaTextError, "permanent"):
            self.run_source("pset name to text A end text. ask text Name? end text, store in name.", prompts.append)
        self.assertEqual(prompts, [])

    def test_input_eof_and_wrong_prompt_type(self):
        def eof(prompt):
            raise EOFError
        for source, reader, message in [("ask text Name? end text, store in name.", eof, "No input"),
                                        ("ask 123, store in name.", eof, "must be text")]:
            with self.subTest(source=source), self.assertRaisesRegex(DeltaTextError, message):
                self.run_source(source, reader)

    def test_invalid_numeric_operations_and_undefined_variables(self):
        for expression, message in [("1 divide 0", "zero"), ("true plus 1", "numbers"),
                                     ("text 2 end text multiply 3", "numbers"), ("unknown", "not been created")]:
            with self.subTest(expression=expression), self.assertRaisesRegex(DeltaTextError, message):
                self.run_source(f"print {expression}.")

    def test_reserved_and_invalid_variable_names(self):
        for name in ("print", "True", "end", "two words", "1name"):
            with self.subTest(name=name), self.assertRaises(DeltaTextError):
                self.run_source(f"set {name} to 1.")

    def test_numeric_limits_report_language_errors(self):
        huge = "9" * 256
        with self.assertRaisesRegex(DeltaTextError, "at most 256"):
            self.run_source(f"print {huge}9.")
        with self.assertRaisesRegex(DeltaTextError, "too large"):
            self.run_source(f"print {huge} multiply {huge} multiply {huge} multiply {huge}.")


if __name__ == "__main__":
    unittest.main()
