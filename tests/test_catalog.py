import dataclasses
import importlib.util
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from deltatext import catalog
from deltatext.compiler import compile_source
from deltatext.runtime import Interpreter
from deltatext.errors import DeltaTextError


class CatalogTests(unittest.TestCase):
    def temporary_registration(self, item):
        catalog.register_library(item)
        self.addCleanup(catalog.REGISTRY.pop,item.id,None)
        if item.runtime_module:self.addCleanup(catalog.MODULE_DOCS.pop,item.runtime_module,None)

    def test_metadata_is_lightweight(self):
        script='import sys,json; import deltatext.catalog; print(json.dumps([k for k in sys.modules if k.startswith(("PySide6","deltatext.stdlib","deltatext.runtime"))]))'
        result=subprocess.run([sys.executable,'-c',script],capture_output=True,text=True,check=True)
        self.assertEqual(json.loads(result.stdout),[])

    def test_requested_categories_and_additional_strings(self):
        self.assertEqual(len(catalog.REGISTRY),20)
        self.assertIn('strings',catalog.REGISTRY)
        self.assertEqual(catalog.runtime_modules(catalog.resolve_libraries()),{'math','random','time','strings','files','game2d','graphics','audio','gui','animation'})

    def test_custom_statuses_match_actual_availability(self):
        self.assertEqual(catalog.STATUS_COLORS,{'IN DEVELOPMENT':'#89918D','BETA':'#FFD84A','ALPHA':'#80FF36'})
        for item in catalog.REGISTRY.values():
            with self.subTest(library=item.id):
                self.assertEqual(item.available,item.status!='IN DEVELOPMENT')
                self.assertTrue(item.description and item.reason)
                if item.available:self.assertTrue(item.templates and item.version)
                else:
                    self.assertFalse(item.templates)
                    with self.assertRaises(catalog.LibraryError):catalog.resolve_libraries(item.id)
        self.assertEqual(catalog.REGISTRY['game2d'].status,'BETA')
        self.assertEqual(catalog.REGISTRY['math'].status,'ALPHA')

    def test_general_automatically_discovers_registered_libraries(self):
        self.temporary_registration(catalog.Library('newlibrary','New library','Test registration','BETA',True,'1',{'answer':'Return 42.'},runtime_module='newlibrary',factory='trusted.factory:create'))
        self.assertIn('newlibrary',catalog.resolve_libraries())
        self.assertIn('newlibrary',catalog.MODULE_DOCS)
        self.assertIn('trusted.factory',catalog.factory_modules())

    def test_specialization_and_dependency_resolution(self):
        self.assertEqual(catalog.resolve_libraries('math'),{'math','core'})
        self.assertEqual(catalog.resolve_libraries('graphics',('random',)),{'graphics','core','random'})
        self.assertEqual(catalog.runtime_modules(catalog.resolve_libraries('audio')),{'audio'})
        self.assertNotIn('ai',catalog.resolve_libraries())

    def test_missing_unavailable_and_circular_dependencies(self):
        for key in ('doesnotexist','ai'):
            with self.assertRaises(catalog.LibraryError):catalog.resolve_libraries('core',(key,))
            with self.assertRaises(catalog.LibraryError):catalog.resolve_libraries('general',(key,))
        self.temporary_registration(catalog.Library('loopa','A','a','BETA',True,'1',dependencies=('loopb',)))
        self.temporary_registration(catalog.Library('loopb','B','b','BETA',True,'1',dependencies=('loopa',)))
        with self.assertRaisesRegex(catalog.LibraryError,'Circular'):catalog.resolve_libraries('loopa')

    def test_invalid_and_duplicate_registration(self):
        with self.assertRaises(catalog.LibraryError):catalog.register_library(catalog.REGISTRY['math'])
        with self.assertRaises(catalog.LibraryError):catalog.register_library(catalog.Library('bad','Bad','Bad','BETA'))
        with self.assertRaises(catalog.LibraryError):catalog.register_library(catalog.Library('bad','Bad','Bad','BETA',True,runtime_module='bad'))
        item=dataclasses.replace(catalog.REGISTRY['math'],id='anothermath')
        with self.assertRaises(catalog.LibraryError):catalog.register_library(item)
        self.assertNotIn('anothermath',catalog.REGISTRY)

    def test_all_templates_parse(self):
        for item in catalog.REGISTRY.values():
            for template in item.templates:
                with self.subTest(library=item.id,template=template.id):compile_source(template.source)

    def test_console_templates_execute_without_writing_data(self):
        with tempfile.TemporaryDirectory() as directory:
            for item in catalog.REGISTRY.values():
                if not item.available or item.id in ('graphics','game2d','gui','applications','animation'):continue
                if item.id=='audio' and importlib.util.find_spec('PySide6') is None:continue
                for template in item.templates:
                    with self.subTest(library=item.id):
                        output=[]
                        Interpreter(output_fn=output.append,input_fn=lambda p:'Marcus',base_directory=directory).run(template.source)
                        self.assertTrue(output)
            self.assertEqual(list(Path(directory).iterdir()),[])

    def test_registered_runtime_exports_match_documentation(self):
        from deltatext.stdlib.libraries import make_module
        engine=Interpreter()
        for name,docs in catalog.MODULE_DOCS.items():
            if name=='game2d':continue  # Its real Qt resource/export tests are in test_game2d.
            module=make_module(engine,name)
            self.assertEqual(set(module.exports),set(docs))

    def test_unknown_runtime_module_keeps_language_diagnostic(self):
        with self.assertRaises(DeltaTextError) as caught:Interpreter().run('import notavailable')
        self.assertEqual(caught.exception.code,'DT2201')

    def test_relevant_guides_and_examples_exist(self):
        root=Path(__file__).resolve().parents[1]
        for item in catalog.REGISTRY.values():
            if not item.available:continue
            for name in catalog.examples_for(item.id):self.assertTrue((root/'examples'/name).is_file(),name)
            for name in catalog.documentation_for(item.id).values():self.assertTrue((root/'docs'/name).is_file(),name)
        self.assertNotIn('2D game guide',catalog.documentation_for('math'))
        self.assertIn('2D game guide',catalog.documentation_for('math',('game2d',)))
