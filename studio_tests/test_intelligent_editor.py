import unittest
from PySide6.QtCore import Qt
from PySide6.QtGui import QTextCursor
from PySide6.QtTest import QTest
from studio_tests.test_stage1 import APP
from deltatext_studio.editor import CodeEditor
from deltatext_studio.intelligence import completions, symbols_before, in_literal_or_comment
from deltatext_studio.syntax import spans
from deltatext_studio.themes import Theme, default_theme


class IntelligentEditorTests(unittest.TestCase):
    def setUp(self):
        self.editor = CodeEditor()
        self.editor.options['auto_keywords'] = False

    def tearDown(self):
        self.editor.completer.popup().hide()
        self.editor.deleteLater()
        APP.processEvents()

    def insert(self, text):
        self.editor.setPlainText(text)
        self.editor.moveCursor(QTextCursor.MoveOperation.End)

    def test_scope_symbols_ignore_literals_and_future_declarations(self):
        source = 'pset limit = 3. if true. let local = 2. end if. print("set fake = 1."). print li'
        names = symbols_before(source, len(source))
        self.assertEqual(set(names), {'limit', 'local'})
        self.assertEqual(names['limit'].category, 'permanent')
        self.assertEqual(symbols_before('print x. set x = 1.', 7), {})

    def test_matching_end_is_prioritized_and_expression_offers_symbols(self):
        source = 'if true. repeat 3 times.\nend '
        entries, prefix, start = completions(source, len(source))
        self.assertEqual((entries[0].label, prefix, source[start:]), ('end repeat', 'end ', 'end '))
        source = 'set health = 100. print he'
        entries, _, _ = completions(source, len(source))
        self.assertEqual(entries[0].label, 'health')
        self.assertNotIn('set', [item.label for item in entries])

    def test_suggestions_suppressed_in_empty_and_unfinished_strings(self):
        for source, position in [('print "".', 7), ('print("if set', 13), ('print text', 10), ('#! set', 6)]:
            with self.subTest(source=source):
                self.assertTrue(in_literal_or_comment(source, position))
                self.assertEqual(completions(source, position)[0], [])

    def test_pairing_skip_and_backspace_one_undo(self):
        QTest.keyClicks(self.editor, '(')
        self.assertEqual((self.editor.toPlainText(), self.editor.textCursor().position()), ('()', 1))
        QTest.keyClicks(self.editor, ')')
        self.assertEqual(self.editor.toPlainText(), '()')
        self.insert('')
        QTest.keyClicks(self.editor, '"')
        self.assertEqual(self.editor.toPlainText(), '""')
        QTest.keyClick(self.editor, Qt.Key.Key_Backspace)
        self.assertEqual(self.editor.toPlainText(), '')
        self.editor.undo()
        self.assertEqual(self.editor.toPlainText(), '""')

    def test_selection_surround_and_disable_pairing(self):
        self.insert('hello')
        self.editor.selectAll()
        QTest.keyClicks(self.editor, '"')
        self.assertEqual(self.editor.toPlainText(), '"hello"')
        self.editor.undo()
        self.assertEqual(self.editor.toPlainText(), 'hello')
        self.insert('')
        self.editor.options['pair_parens'] = False
        QTest.keyClicks(self.editor, '(')
        self.assertEqual(self.editor.toPlainText(), '(')

    def test_escaped_quotes_do_not_pair_and_unmatched_close_gives_hint(self):
        self.insert('print("a\\')
        QTest.keyClicks(self.editor, '"')
        self.assertEqual(self.editor.toPlainText(), 'print("a\\"')
        self.insert('')
        hints = []
        self.editor.editing_hint.connect(hints.append)
        QTest.keyClicks(self.editor, ')')
        self.assertTrue(hints)

    def test_block_completion_is_optional_and_undoable(self):
        self.editor.options['auto_blocks'] = True
        self.insert('if true.')
        QTest.keyClick(self.editor, Qt.Key.Key_Return)
        self.assertEqual(self.editor.toPlainText(), 'if true.\n    \nend if.')
        self.editor.undo()
        self.assertEqual(self.editor.toPlainText(), 'if true.')

    def test_manual_completion_replaces_end_phrase(self):
        self.insert('if true.\nend ')
        self.editor.show_completions(True)
        label = next(label for label in self.editor.completion_items if label.startswith('end if '))
        self.editor.insert_completion(label)
        self.assertEqual(self.editor.toPlainText(), 'if true.\nend if')

    def test_block_completion_independent_of_auto_indent(self):
        self.editor.auto_indent = False
        self.editor.options['auto_blocks'] = True
        self.insert('repeat 2 times.')
        QTest.keyClick(self.editor, Qt.Key.Key_Return)
        self.assertEqual(self.editor.toPlainText(), 'repeat 2 times.\n    \nend repeat.')

    def test_pairing_and_pair_deletion_preserve_literal_characters(self):
        for source in ('print text () end text.', 'print "()".'):
            with self.subTest(source=source):
                self.insert(source)
                cursor = self.editor.textCursor()
                cursor.setPosition(source.index('(') + 1)
                self.editor.setTextCursor(cursor)
                QTest.keyClick(self.editor, Qt.Key.Key_Backspace)
                self.assertEqual(self.editor.toPlainText(), source.replace('()', ')'))

    def test_automatic_popup_keyboard_selection_acceptance_and_escape(self):
        self.editor.options['auto_keywords'] = True
        self.editor.show()
        for accept in (Qt.Key.Key_Tab, Qt.Key.Key_Return):
            self.insert('')
            QTest.keyClicks(self.editor, 'pr')
            APP.processEvents()
            popup = self.editor.completer.popup()
            self.assertTrue(popup.isVisible())
            # Qt grabs physical keys for its popup. Send synthetic keys to
            # that surface, rather than bypassing the grab with editor events.
            self.assertTrue(popup.currentIndex().isValid())
            QTest.keyClick(popup, accept)
            self.assertEqual(self.editor.toPlainText(), 'print')
        self.insert('pr')
        QTest.keyClick(self.editor, Qt.Key.Key_Space, Qt.KeyboardModifier.ControlModifier)
        self.assertTrue(self.editor.completer.popup().isVisible())
        QTest.keyClick(self.editor.completer.popup(), Qt.Key.Key_Escape)
        self.assertFalse(self.editor.completer.popup().isVisible())
        self.assertEqual(self.editor.toPlainText(), 'pr')
        self.insert('')
        self.editor.show_completions(True)
        popup = self.editor.completer.popup()
        first = popup.currentIndex().data()
        QTest.keyClick(popup, Qt.Key.Key_Down)
        self.assertNotEqual(popup.currentIndex().data(), first)
        QTest.keyClick(popup, Qt.Key.Key_Up)
        self.assertEqual(popup.currentIndex().data(), first)

    def test_keyword_hover_uses_documentation_and_can_be_disabled(self):
        from unittest.mock import patch
        from PySide6.QtCore import QEvent, QPoint
        from PySide6.QtGui import QHelpEvent
        self.insert('print("Hi").')
        self.editor.show()
        APP.processEvents()
        event = QHelpEvent(QEvent.Type.ToolTip, QPoint(8, 8), QPoint(8, 8))
        with patch('deltatext_studio.editor.QToolTip.showText') as show:
            self.editor.viewportEvent(event)
            self.assertTrue(show.called)
            self.assertIn('Display', show.call_args.args[1])
        self.editor.options['hover_docs'] = False
        with patch('deltatext_studio.editor.QToolTip.showText') as show:
            self.editor.viewportEvent(event)
            self.assertFalse(show.called)

    def test_read_only_preview_blocks_all_editing_helpers(self):
        self.insert('if true.')
        self.editor.options['auto_blocks'] = True
        self.editor.setReadOnly(True)
        for key in ('(', '"'):
            QTest.keyClicks(self.editor, key)
        for key in (Qt.Key.Key_Tab, Qt.Key.Key_Return, Qt.Key.Key_Backspace):
            QTest.keyClick(self.editor, key)
        self.editor.show_completions(True)
        self.editor.insert_completion('print')
        self.assertEqual(self.editor.toPlainText(), 'if true.')
        self.assertFalse(self.editor.completer.popup().isVisible())

    def test_new_highlighting_categories_and_incomplete_strings(self):
        source = 'print("if = 100. \\" still text"). end if.'
        tokens = [(source[a:b], kind) for a,b,kind in spans(source)]
        self.assertIn(('print','command'),tokens)
        self.assertIn(('(', 'punctuation'),tokens)
        self.assertEqual(next(value for value,kind in tokens if kind == 'literal'), 'if = 100. \\" still text')
        self.assertEqual(tokens[-3:], [('end','ending'),('if','ending'),('.','ending')])

    def test_old_themes_migrate_without_losing_custom_colors(self):
        data = default_theme().to_dict()
        del data['colors']['punctuation']
        data['colors']['literal'] = '#80EEEE'
        loaded = Theme.from_dict(data)
        self.assertEqual(loaded.colors['literal'], '#80EEEE')
        self.assertEqual(loaded.colors['punctuation'], '#C5CCD1')

    def test_every_keyword_and_phrase_has_an_explanation(self):
        from deltatext.parser import RESERVED
        from deltatext_studio.intelligence import DOCS, PHRASES, hover_description
        self.assertTrue((RESERVED | set(PHRASES)) <= DOCS.keys())
        for word in RESERVED | set(PHRASES):
            self.assertGreater(len(DOCS[word]), 15, word)
            self.assertNotIn('DeltaText '+word+' keyword', DOCS[word])
        self.assertIn('equal', hover_description('equals', '', 0))

    def test_popup_uses_explanations_for_previously_generic_words(self):
        for prefix, word, meaning in [('e','end','closing phrase'), ('e','equal','boundary'),
                                       ('e','equals','two values'), ('read f','file','filename'),
                                       ('repeat 3 ti','times','three times')]:
            with self.subTest(word=word):
                self.insert(prefix)
                self.editor.show_completions(True)
                descriptions={item.label:item.description for item,_,_ in self.editor.completion_items.values()}
                self.assertIn(meaning,descriptions[word])

    def test_mid_instruction_keywords_and_incomplete_phrases(self):
        for source, expected in [('test if', 'if'), ('if health i', 'is'),
                                 ('if health is equ', 'equal'), ('if true o', 'or'),
                                 ('read fi', 'file'), ('write "Hi" to fi', 'file'),
                                 ('print te', 'text'), ('if true. print 1. en', 'end if'),
                                 ('test end', 'end if'), ('if health is greater than or equ', 'equal')]:
            with self.subTest(source=source):
                self.insert(source)
                self.editor.show_completions(True)
                labels = [item.label for item, _, _ in self.editor.completion_items.values()]
                self.assertIn(expected, labels)
                self.assertGreater(self.editor.completer.completionCount(), 0)

    def test_english_literal_only_offers_its_closing_delimiter(self):
        source = 'print text Hello end t'
        self.insert(source)
        self.editor.show_completions(True)
        self.assertEqual(len(self.editor.completion_items), 1)
        label = next(iter(self.editor.completion_items))
        self.editor.insert_completion(label)
        self.assertEqual(self.editor.toPlainText(), 'print text Hello end text')
        for source in ('print "Hello end t', '#! end t', 'print text if'):
            self.assertEqual(completions(source, len(source))[0], [])
