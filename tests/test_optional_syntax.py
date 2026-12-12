import tempfile
import unittest
from pathlib import Path
from deltatext.errors import DeltaTextError
from deltatext.runtime import Interpreter


class OptionalSyntaxTests(unittest.TestCase):
    def run_code(self, source):
        lines = []
        engine = Interpreter(output_fn=lines.append).run(source, "optional.dt")
        return lines, engine

    def test_original_and_alternative_styles(self):
        for source in ('let health to 100. if health is 100. print text Healthy end text. end if.',
                       'let health = 100. if health = 100. print("Healthy"). end if.'):
            self.assertEqual(self.run_code(source)[0], ["Healthy"])

    def test_all_assignment_aliases_and_constant_protection(self):
        for keyword in ('set', 'let', 'pset', 'plet'):
            output, engine = self.run_code(f'{keyword} value = 100. print(value).')
            self.assertEqual(output, ['100'])
            if keyword.startswith('p'):
                for update in ('set', 'let', 'pset', 'plet'):
                    with self.assertRaisesRegex(DeltaTextError, 'permanent'):
                        engine.run(f'{update} value = 50.')

    def test_equality_never_assigns_and_combines_with_logic(self):
        lines, engine = self.run_code('set health = 75. print health = 100, health == 75, health != 100. if health = 75 and not health = 100. print("Ready"). end if.')
        self.assertEqual(lines, ['false true true', 'Ready'])
        self.assertEqual(engine.scope.lookup('health').value, 75)

    def test_mixed_literals_and_print_arguments(self):
        self.assertEqual(self.run_code('let name = "Marcus". print(text Hello end text, name, "!").')[0], ['Hello Marcus !'])

    def test_quoted_punctuation_keywords_escapes_and_multiline(self):
        source = r'print("if health = 100. #! end text.\nHe said \"Hi\".\\\t").'
        self.assertEqual(self.run_code(source)[0], ['if health = 100. #! end text.\nHe said "Hi".\\\t'])
        self.assertEqual(self.run_code('print "first\nsecond".')[0], ['first\nsecond'])

    def test_grouped_math_and_boolean_expressions(self):
        self.assertEqual(self.run_code('set x = (2 plus 3) multiply 4. print(x, (true or false) and false).')[0], ['20 false'])

    def test_file_paths_and_contents_can_be_quoted(self):
        with tempfile.TemporaryDirectory() as folder:
            engine = Interpreter(base_directory=folder, output_fn=lambda value: None)
            engine.run('write "first." to file "data.txt". append "more" to file "data.txt". read file "data.txt", store in result.')
            self.assertEqual((Path(folder)/'data.txt').read_text(), 'first.more')

    def test_incomplete_and_invalid_syntax(self):
        for source in ('print("Hello).', 'print("Hello".', 'set x = .', 'set x == 1.', 'print 1 = 1 = 1.', r'print "bad\q".', 'print().', 'print 1).'):
            with self.subTest(source=source), self.assertRaises(DeltaTextError):
                self.run_code(source)

    def test_deep_groups_produce_language_errors(self):
        with self.assertRaises(DeltaTextError):
            self.run_code('print ' + '(' * 300 + '1' + ')' * 300 + '.')

    def test_original_text_backslashes_are_unchanged(self):
        self.assertEqual(self.run_code(r'print text C:\new\test end text.')[0], [r'C:\new\test'])
