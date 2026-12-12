import tempfile
import unittest
from pathlib import Path
from deltatext.compiler import compile_source
from deltatext.runtime import Interpreter
from deltatext.errors import DeltaTextError
from deltatext.diagnostics import analyze
from deltatext.cli import repl
from deltatext import nodes as n


class ConditionChoiceTests(unittest.TestCase):
    def setUp(self):
        self.output=[]
        self.folder=tempfile.TemporaryDirectory();self.addCleanup(self.folder.cleanup)
        self.engine=Interpreter(base_directory=self.folder.name,output_fn=self.output.append)

    def run_code(self,source):
        self.engine.run(source)
        return self.output

    def test_user_example_and_case_normalization(self):
        for separator in (',','or'):
            for value in ('NO','Nuh Uh Tiwn','other'):
                self.output.clear()
                self.run_code(f'let answer2="{value}"\nif lower(answer2) is "nuh uh tiwn" {separator} "no"\nprint "yuh uh"\nend if')
                self.assertEqual(self.output,[] if value=='other' else ['yuh uh'])

    def test_all_equality_spellings_and_period_styles(self):
        for operator in ('is','equals','=','=='):
            for ending in ('.',''):
                self.output.clear()
                self.run_code(f'let x=2{ending}\nif x {operator} 1,2 or 3{ending}\nprint "match"{ending}\nend if{ending}')
                self.assertEqual(self.output,['match'])

    def test_short_circuit_and_subject_evaluated_once(self):
        self.run_code('let calls=0. function subject(). set calls=calls+1. return "b". end function. '
                      'function fail(). print "unwanted". return 1/0. end function. '
                      'if subject() is "a", "b", fail(). print calls. end if.')
        self.assertEqual(self.output,['1'])

    def test_choices_evaluated_lazily_in_order(self):
        self.run_code('let calls=0. function choice(value). set calls=calls+1. return value. end function. '
                      'if 3 is choice(1),choice(2),choice(3),choice(4). print calls. end if.')
        self.assertEqual(self.output,['3'])

    def test_variables_arithmetic_collections_and_boolean_choices(self):
        self.run_code('let second=2. check if 2 is 0,second,1+1,store in a. '
                      'check if true is false,true,store in b. '
                      'let items=[1,2]. check if items is [3],items,store in c. '
                      'check if null is "none" or null,store in d. print a,b,c,d.')
        self.assertEqual(self.output,['true true true true'])

    def test_boolean_or_and_precedence_are_preserved(self):
        self.run_code('let flag=true. let x="b". '
                      'check if x is "a" or flag,store in a. '
                      'check if x is "a" or true and false,store in b. '
                      'check if x is "a" or "b" and false,store in c. '
                      'check if x is "a", "b" and flag,store in d. '
                      'check if x is "a" or "z" or 1 is 1,store in e. '
                      'print a,b,c,d,e.')
        self.assertEqual(self.output,['true false false true true'])
        with self.assertRaises(DeltaTextError):self.run_code('if true and "b". end if.')

    def test_or_keeps_precedence_short_circuit_and_lifetime(self):
        self.run_code('check if "a" is "a" or "b" and false,store in a. '
                      'if "a" is "a" or "b" and missing. print a. end if. '
                      'let calls=0. function subject(). set calls=calls+1. return "c". end function. '
                      'check if false and subject() is "a" or "b" or "c",store in b. print b,calls. '
                      'let x=0. while x is 0 or 1. set x=x+1. end while. print x. '
                      'check if subject() is "a" or "b" or "c",store in c. print c,calls.')
        self.assertEqual(self.output,['true','true 1','2','true 2'])
        self.assertEqual(self.engine.choice_frames,[])
        self.run_code('let y=2. check if false and 0 is 1 or 2 and y is 1 or 2,store in recent. print recent.')
        self.assertEqual(self.output[-1],'true')
        with self.assertRaises(DeltaTextError):self.run_code('if "b" is "a" or "b" and missing. end if.')
        self.assertEqual(self.engine.choice_frames,[])

    def test_not_and_parenthesized_choice_groups(self):
        self.run_code('check if not ("b" is "a", "b"),store in a. '
                      'check if ("b" is "a" or "b") and (2 is 1,2),store in b. print a,b.')
        self.assertEqual(self.output,['false true'])

    def test_nested_if_when_else_and_continuations(self):
        self.run_code('let x="b". if x is "a","z". print "wrong". '
                      'else if x is "c" or "b". when x is "d","b" then. print "nested". end when. end if. '
                      'then if x is "a","b". print "then". end then if. then do. print "do". end then do. '
                      'when x is "a","z". print "wrong". else when x is "b","c". print "else when". end when.')
        self.assertEqual(self.output,['nested','then','do','else when'])

    def test_while_functions_and_modules(self):
        (Path(self.folder.name).resolve()/'choose.dt').write_text('function allowed(x). check if x is 1,2,store in result. return result. end function.',encoding='utf-8')
        self.run_code('import "choose.dt" as choose. let x=1. while x is 1 or 2. print choose.allowed(x). set x=x+1. end while.')
        self.assertEqual(self.output,['true','true'])

    def test_call_list_print_and_store_commas_keep_their_roles(self):
        self.run_code('function two(a,b). return b. end function. '
                      'check if two(1,2) is 0,2,store in result. '
                      'check if two((1 is 0,1),2) is 2,3,store in called. '
                      'let values=[1 is 1,2]. print result,called,values[1].')
        self.assertEqual(self.output,['true true 2'])
        tree=compile_source('if two(1 is 1,2) is 2. end if.')
        self.assertEqual(len(tree[0].branches[0][0].left.arguments),2)

    def test_decimals_properties_comments_crlf_and_multiline(self):
        self.run_code('create table named unit. set unit.health=1.25.\r\n'
                      'if unit.health is (\r\n0.5\r\n), #! choices continue\r\n1.25 or 2.5\r\n'
                      'print text A.B end text\r\nend if')
        self.assertEqual(self.output,['A.B'])
        self.run_code('check if -2 is -1 or (-2),store in signed. print signed.')
        self.assertEqual(self.output[-1],'true')

    def test_full_or_conditions_keep_legacy_tree(self):
        for source in ('if 1 is 2 or true. end if.', 'if 1 is 2 or 2 is 2. end if.',
                       'if true or false and true. end if.', 'if 1 is 2 or (2 is 2). end if.'):
            condition=compile_source(source)[0].branches[0][0]
            self.assertIsInstance(condition,n.Binary);self.assertEqual(condition.operator,'or')

    def test_invalid_choice_lists_are_specific_and_offer_no_unsafe_fix(self):
        for condition in ('x is "a",','x is "a",,"b"','x is not "a","b"',
                          'x < 1,2','x is "a",y is "b"','true,false'):
            diagnostic=analyze('let x="b". '+f'if {condition}. end if.')[0]
            self.assertEqual(diagnostic['code'],'DT1010',condition)
            self.assertFalse(diagnostic.get('fixes'))
        source='if "b" is "a", "b" is "c". end if.'
        error=analyze(source)[0];self.assertEqual(error['column'],source.index(',')+1)

    def test_analysis_visits_all_choices_and_avoids_false_warnings(self):
        warnings=analyze('let x="a". if x is "b", missing. end if.')
        self.assertEqual([item['code'] for item in warnings],['DT2001'])
        self.assertEqual(analyze('let x="a". check if x is "b","a",store in result. print result.'),[])

    def test_limits_and_single_choice_legacy_ast(self):
        tree=compile_source('if 1 is 1. end if.')
        self.assertIsInstance(tree[0].branches[0][0],n.Binary)
        source='if 0 is '+','.join(map(str,range(256)))+'. end if.'
        compile_source(source)
        with self.assertRaises(DeltaTextError) as caught:compile_source(source.replace('. end if.',',256. end if.'))
        self.assertEqual(caught.exception.code,'DT4001')
        with self.assertRaises(DeltaTextError):Interpreter(max_steps=15).run('while 1 is 1,2. end while.')

    def test_repl_accumulates_choice_conditions(self):
        lines=iter(('let x="no"','if x is "yes", "no"','print "match"','end if',':quit'))
        errors=[]
        def read(prompt):
            try:return next(lines)
            except StopIteration:raise EOFError
        repl(input_fn=read,output_fn=self.output.append,error_fn=errors.append)
        self.assertIn('match',self.output);self.assertEqual(errors,[])

    def test_history_validation_still_rejects_calls_in_choice_index(self):
        with self.assertRaises(DeltaTextError) as caught:
            compile_source('then if table[(1 is 0,fail())] was changed. end then if.')
        self.assertEqual(caught.exception.code,'DT2404')

    def test_invalid_or_and_incomplete_choice(self):
        for condition in ('"b" is not "a" or "b"','1 > 0 or 2'):
            with self.assertRaises(DeltaTextError) as caught:compile_source('if '+condition+'. end if.')
            self.assertEqual(caught.exception.code,'DT1010')
        with self.assertRaises(DeltaTextError) as caught:compile_source('if "b" is "a",')
        self.assertTrue(caught.exception.incomplete)


if __name__=='__main__':unittest.main()
