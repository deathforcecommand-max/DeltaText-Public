import unittest

from deltatext.errors import DeltaTextError
from deltatext.lexer import Lexer
from deltatext.runtime import Interpreter


class TextAndPrintingTests(unittest.TestCase):
    def output(self, source):
        lines = []
        Interpreter(output_fn=lines.append).run(source, "example.dt")
        return lines

    def test_comments_case_and_multiple_instructions(self):
        self.assertEqual(self.output("#! ignored.\nPrInT TeXt Hello World EnD TeXt. print text Goodbye end text."),
                         ["Hello World", "Goodbye"])

    def test_literal_punctuation_keywords_and_comments(self):
        self.assertEqual(self.output("print text if, while. #! set == != end text."),
                         ["if, while. #! set == !="])

    def test_multiline_and_escaped_delimiter(self):
        self.assertEqual(self.output("print text first\nsecond end end text last end text."),
                         ["first\nsecond end text last"])

    def test_literal_whitespace_and_empty(self):
        self.assertEqual(self.output("print text  spaced  end text, text end text."), [" spaced  "])

    def test_decimal_and_instruction_period_are_distinct(self):
        self.assertEqual([(t.kind, t.value) for t in Lexer("12.50. 2.").tokenize()][:-1],
                         [("NUMBER", "12.50"), ("DOT", "."), ("NUMBER", "2"), ("DOT", ".")])

    def test_source_locations_after_multiline_text(self):
        tokens = Lexer("print text a\nb end text.\nprint text c end text.").tokenize()
        self.assertEqual((tokens[3].line, tokens[3].column), (3, 1))

    def test_missing_text_end_has_source_location(self):
        with self.assertRaises(DeltaTextError) as caught:
            self.output("\nprint text unfinished")
        self.assertEqual(caught.exception.line, 2)
        self.assertIn("end text", str(caught.exception))
        self.assertIn("example.dt", str(caught.exception))

    def test_invalid_instructions_and_punctuation(self):
        for source, message in [("prnit text hi end text.", "Did you mean print"),
                                ("print text hi end text print 2.", "separator"),
                                ("print @.", "character")]:
            with self.subTest(source=source), self.assertRaises(DeltaTextError) as caught:
                self.output(source)
            self.assertIn(message, str(caught.exception))

    def test_parse_error_prevents_partial_output(self):
        lines = []
        with self.assertRaises(DeltaTextError):
            Interpreter(output_fn=lines.append).run("print text hello end text. unknown.")
        self.assertEqual(lines, [])


if __name__ == "__main__":
    unittest.main()
