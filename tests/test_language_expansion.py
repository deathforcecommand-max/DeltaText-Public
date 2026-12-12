import tempfile
import unittest
from pathlib import Path
from decimal import Decimal
from deltatext.runtime import Interpreter
from deltatext.errors import DeltaTextError


class LanguageExpansionTests(unittest.TestCase):
    def run_code(self,source,answers=(),**kwargs):
        output=[]; entries=iter(answers)
        def read(prompt):
            try:return next(entries)
            except StopIteration:raise EOFError
        engine=Interpreter(output_fn=output.append,input_fn=read,**kwargs).run(source,'expanded.dt')
        return output,engine

    def test_input_conversions_empty_and_repeated_requests(self):
        out,_=self.run_code('let name = input("Name?"). plet year = integer(input()). let cost = decimal(input()). print name, year, cost, input().',['Marcus','4089','12.50',''])
        self.assertEqual(out,['Marcus 4089 12.5 '])
        for value in ('hello','2.5','', 'true'):
            with self.assertRaises(DeltaTextError) as caught:self.run_code('let n = integer(input()).',[value])
            self.assertEqual(caught.exception.code,'DT2010')

    def test_constant_is_checked_before_input_side_effect(self):
        calls=[]
        engine=Interpreter(input_fn=lambda p:calls.append(p) or '2')
        with self.assertRaises(DeltaTextError):engine.run('plet x = 1. set x = input("Do not ask").')
        self.assertEqual(calls,[])

    def test_symbolic_mixed_math_and_precedence(self):
        out,_=self.run_code('print 2 + 3 * 4, (2 plus 3)*4, 2 ** 3 ** 2, minus 2 power 2, 5%2, -5.0 modulo 2, 5 modulo -2. print 3>2, 3<=3, 4>=5, 1<2 and 2!=3.')
        self.assertEqual(out,['14 20 512 -4 1 1 -1','true true false true'])
        for source in ('print 1%0.','print 2**10000000.','print 2 power 0.5.'):
            with self.assertRaises(DeltaTextError):self.run_code(source)

    def test_functions_recursion_parameters_scope_and_return(self):
        source='let x=99. function add(x,y). let local=1. return x+y+local. end function. function fact(n). if n<=1. return 1. end if. return n*fact(n-1). end function. print add(2,3), fact(6), x.'
        out,engine=self.run_code(source)
        self.assertEqual(out,['6 720 99']); self.assertIsNone(engine.scope.lookup('local'))

    def test_function_input_and_null_return(self):
        out,_=self.run_code('function askone(). return input("Name?"). end function. function empty(). end function. print askone(), empty().',['Marcus'])
        self.assertEqual(out,['Marcus null'])

    def test_numeric_library_ignores_host_decimal_context(self):
        from decimal import localcontext, ROUND_UP
        with localcontext() as context:
            context.prec=2; context.rounding=ROUND_UP
            output,_=self.run_code('import math. print math.abs(-12.345), math.round(2.45,1), math.sqrt(81).')
        self.assertEqual(output,['12.345 2.4 9'])

    def test_invalid_module_alias_is_rejected_before_side_effects(self):
        with tempfile.TemporaryDirectory() as folder:
            Path(folder,'bad-name.dt').write_text('write "bad" to file "side-effect.txt".')
            with self.assertRaises(DeltaTextError):self.run_code('import "bad-name.dt".',base_directory=folder)
            self.assertFalse(Path(folder,'side-effect.txt').exists())

    def test_shared_collection_display_cannot_expand_exponentially(self):
        from deltatext.data import ListValue
        from deltatext.values import display
        value=ListValue(['x'*10000])
        for _ in range(12): value=ListValue([value]*100)
        text=display(value)
        self.assertLess(len(text),100000)
        self.assertIn('<display limit>',text)

    def test_function_arity_depth_and_invalid_control_flow(self):
        for source in ('function f(a). return a. end function. print f().',
                       'function f(). return f(). end function. call f().', 'return 1.', 'break.', 'continue.',
                       'while true. function f(). break. end function. end while.'):
            with self.subTest(source=source),self.assertRaises(DeltaTextError):self.run_code(source)

    def test_nested_break_continue_ranges_and_shared_loop_variables(self):
        out,_=self.run_code('let n=0. for each i in range(5). if i=1. continue. end if. repeat 3 times. let n=n+1. break. end repeat. if i=3. break. end if. end for. print n,i. while true. break. end while.')
        self.assertEqual(out,['3 3'])

    def test_tables_lists_nested_properties_and_membership(self):
        source='create table named soldier. set soldier.health=100. set soldier.name="Marcus". set soldier.items=["medkit", "rifle"]. create table named stats. set stats.owner=soldier. set stats.owner.health=75. call push(soldier.items,"ammo"). print soldier.health, length(soldier.items), contains(soldier.items,"ammo"), soldier.items[0]. call remove(soldier,"name"). print length(soldier).'
        out,_=self.run_code(source); self.assertEqual(out,['75 3 true medkit','2'])

    def test_permanent_collections_protect_aliases_and_cycles_display(self):
        with self.assertRaises(DeltaTextError) as caught:
            self.run_code('let a=[1]. plet fixed=a. set a[0]=2.')
        self.assertEqual(caught.exception.code,'DT2002')
        out,_=self.run_code('create table named a. set a.self=a. print a.')
        self.assertIn('cycle',out[0])

    def test_no_negative_indexes_or_python_attributes(self):
        for source in ('let a=[1]. print a[-1].','let a=[1]. set a[9]=3.',
                       'let a="text". print a.__class__.','import math. print math.__dict__.'):
            with self.assertRaises(DeltaTextError):self.run_code(source)

    def test_try_catch_has_structured_error_and_cannot_bypass_step_limit(self):
        out,_=self.run_code('try. print 1/0. catch problem. print problem.code. end try.')
        self.assertEqual(out,['DT2003'])
        with self.assertRaises(DeltaTextError) as caught:self.run_code('while true. try. print 1. catch e. end try. end while.',max_steps=20)
        self.assertEqual(caught.exception.code,'DT4001')

    def test_strings_and_contextual_keyword_variable_compatibility(self):
        out,_=self.run_code('let input=5. let function=2. let power=3. print input,function,power. print upper("abc"),lower("XYZ"),join("-",split("a,b",",")),replace("ab","b","c"),contains("Marcus","arc").')
        self.assertEqual(out,['5 2 3','ABC xyz a-b ac true'])


class ModulesAndManagedFilesTests(unittest.TestCase):
    def setUp(self):
        self.folder=tempfile.TemporaryDirectory(); self.addCleanup(self.folder.cleanup)
        self.root=Path(self.folder.name).resolve()
    def run_code(self,source):
        out=[]; engine=Interpreter(base_directory=self.root,output_fn=out.append).run(source,'main.dt')
        return out,engine

    def test_allowlisted_libraries_and_seeded_random(self):
        out,_=self.run_code('import math. import strings. import random. call random.seed(42). let a=random.integer(1,1000). call random.seed(42). print a=random.integer(1,1000), math.abs(-5),math.sqrt(9),math.min(3,2),strings.upper("ok").')
        self.assertEqual(out,['true 5 3 2 OK'])
        with self.assertRaises(DeltaTextError):self.run_code('import os.')

    def test_user_modules_alias_cache_and_relative_function_context(self):
        (self.root/'sub').mkdir()
        (self.root/'sub'/'data.txt').write_text('from module',encoding='utf-8')
        (self.root/'sub'/'helper.dt').write_text('print "loaded". function readit(). read file "data.txt", store in data. return data. end function.',encoding='utf-8')
        out,_=self.run_code('import "sub/helper.dt" as helper. import "sub/helper.dt" as helper. print helper.readit().')
        self.assertEqual(out,['loaded','from module'])

    def test_module_cycle_missing_and_conflicts(self):
        (self.root/'a.dt').write_text('import "b.dt".'); (self.root/'b.dt').write_text('import "a.dt".')
        for source in ('import "a.dt".','import "missing.dt".','let math=1. import math.','import "host.py".'):
            with self.assertRaises(DeltaTextError):self.run_code(source)

    def test_with_modes_lines_entire_file_and_close_on_error(self):
        source='with open "data.txt" for writing as file. write "one\\ntwo" to file. end with. with open "data.txt" for "a" as file. append "!" to file. end with. with open "data.txt" for reading as file. read line from file, store in first. read from file, store in rest. end with. print first, rest.'
        out,engine=self.run_code(source)
        self.assertEqual(out,['one\n two!']); self.assertTrue(engine.scope.lookup('file').value.stream.closed)
        with self.assertRaises(DeltaTextError):engine.run('read from file, store in other.')
        engine=Interpreter(base_directory=self.root)
        with self.assertRaises(DeltaTextError):engine.run('with open "data.txt" for reading as file. print 1/0. end with.')
        self.assertTrue(engine.scope.lookup('file').value.stream.closed)

    def test_with_closes_on_return_and_files_library(self):
        out,_=self.run_code('import files. call files.write_text("data.txt","hello"). function get(). with open "data.txt" for reading as file. return inputless(file). end with. end function. function inputless(h). read from h, store in contents. return contents. end function. print get(),files.exists("data.txt"),length(files.read_lines("data.txt")).')
        self.assertEqual(out,['hello true 1'])

    def test_bad_modes_permissions_and_source_protection(self):
        for source in ('with open "missing.txt" for reading as file. end with.',
                       'with open "data.txt" for "bad" as file. end with.'):
            with self.assertRaises(DeltaTextError):self.run_code(source)
        from deltatext_studio.worker import ProtectedFiles
        path=self.root/'source.dt'; path.write_text('keep')
        engine=Interpreter(base_directory=self.root); engine.files=ProtectedFiles(self.root,[path])
        with self.assertRaises(DeltaTextError):engine.run('with open "source.dt" for writing as file. end with.')
        self.assertEqual(path.read_text(),'keep')

    @unittest.skipUnless(__import__('os').name=='nt','Windows case-insensitive module paths')
    def test_windows_module_case_aliases_execute_only_once(self):
        path=self.root/'Helpers.dt'; path.write_text('print "loaded". let answer=42.')
        out,_=self.run_code('import "Helpers.dt" as first. import "helpers.dt" as second. print first is second.')
        self.assertEqual(out,['loaded','true'])
