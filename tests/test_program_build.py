import hashlib
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from deltatext import __version__
from deltatext.bundler import BuildError, build_program
from deltatext.errors import DeltaTextError
from deltatext.standalone import FORMAT, METADATA_CAPACITY, METADATA_NAME, SOURCE_CAPACITY, SOURCE_NAME, read_program


class ProgramBuildTests(unittest.TestCase):
    def setUp(self):
        self.folder=tempfile.TemporaryDirectory()
        self.addCleanup(self.folder.cleanup)
        self.root=Path(self.folder.name).resolve()
        self.template=self.root/'runtime'; self.template.mkdir()
        self.runtime=self.template/'DeltaText Runtime.exe'
        self.layout={'format':FORMAT,'language_version':__version__,
                     'source_offset':64,'metadata_offset':64+SOURCE_CAPACITY+32}
        self.runtime.write_bytes(b'MZ'+b'\0'*(self.layout['metadata_offset']+METADATA_CAPACITY-2))
        self.layout.update(bytes=self.runtime.stat().st_size,sha256=hashlib.sha256(self.runtime.read_bytes()).hexdigest())
        self.manifest=self.template/'template.json'
        self.manifest.write_text(json.dumps(self.layout),encoding='utf-8')
        self.output=self.root/'My program.exe'

    def build(self, source='print("Ready").', **kwargs):
        return build_program(source,self.output,template=self.template,**kwargs)

    def extract(self):
        data=self.output.read_bytes()
        (self.root/SOURCE_NAME).write_bytes(data[self.layout['source_offset']:self.layout['source_offset']+SOURCE_CAPACITY])
        (self.root/METADATA_NAME).write_bytes(data[self.layout['metadata_offset']:self.layout['metadata_offset']+METADATA_CAPACITY])
        return read_program(self.root)

    def test_exact_utf8_source_and_no_private_paths_in_metadata(self):
        source='print("first\r\nsecond café").'
        original=self.runtime.read_bytes()
        self.build(source,filename=str(self.root/'private'/'my-program.dt'))
        actual, metadata=self.extract()
        self.assertEqual(actual,source)
        self.assertEqual(metadata['filename'],'my-program.dt')
        self.assertNotIn(str(self.root),json.dumps(metadata))
        self.assertEqual(self.runtime.read_bytes(),original)

    def test_invalid_syntax_never_changes_existing_output(self):
        self.output.write_bytes(b'previous good executable')
        with self.assertRaises(DeltaTextError):
            self.build('if true.',overwrite=True)
        self.assertEqual(self.output.read_bytes(),b'previous good executable')

    def test_build_does_not_execute_file_instructions(self):
        self.build('write "data" to file "never-written.txt".')
        self.assertFalse((self.root/'never-written.txt').exists())

    def test_nested_modules_are_embedded_and_execute_after_sources_move(self):
        from deltatext.runtime import Interpreter
        folder=self.root/'support'; folder.mkdir()
        (folder/'maths.dt').write_text('function add(a,b). return a+b. end function.')
        (folder/'helpers.dt').write_text('import "maths.dt" as m. function result(n). return m.add(n,1). end function.')
        source='import "support/helpers.dt" as h. print h.result(41).'
        self.build(source,base_directory=self.root)
        actual,metadata=self.extract()
        self.assertEqual(set(metadata['modules']),{'support/helpers.dt','support/maths.dt'})
        (folder/'helpers.dt').unlink(); (folder/'maths.dt').unlink()
        output=[]
        Interpreter(base_directory=self.root,embedded_modules=metadata['modules'],output_fn=output.append).run(actual)
        self.assertEqual(output,['42'])

    def test_invalid_imports_fail_before_any_output_is_changed(self):
        self.output.write_bytes(b'keep')
        for source in ('import "missing.dt".', 'import "../outside.dt" as outside.'):
            with self.assertRaises(BuildError): self.build(source,base_directory=self.root,overwrite=True)
            self.assertEqual(self.output.read_bytes(),b'keep')
        (self.root/'bad.dt').write_text('if true.')
        with self.assertRaises(DeltaTextError): self.build('import "bad.dt".',base_directory=self.root,overwrite=True)
        self.assertEqual(self.output.read_bytes(),b'keep')

    def test_existing_output_requires_explicit_replacement(self):
        self.output.write_bytes(b'keep')
        with self.assertRaises(BuildError): self.build()
        self.assertEqual(self.output.read_bytes(),b'keep')
        self.build(overwrite=True)
        self.assertEqual(self.extract()[0],'print("Ready").')

    def test_io_failure_preserves_previous_output_and_removes_partial(self):
        self.output.write_bytes(b'keep')
        with patch('deltatext.bundler.shutil.copyfile',side_effect=OSError('disk full')):
            with self.assertRaises(BuildError): self.build(overwrite=True)
        self.assertEqual(self.output.read_bytes(),b'keep')
        self.assertEqual(list(self.root.glob('.deltatext-build-*.part')),[])

    def test_protected_source_and_runtime_are_not_overwritten(self):
        self.output.write_bytes(b'keep')
        with self.assertRaises(BuildError): self.build(overwrite=True,protected=[self.output])
        with self.assertRaises(BuildError):
            build_program('print 1.',self.runtime,template=self.template,overwrite=True)
        self.assertEqual(self.output.read_bytes(),b'keep')

    def test_corrupt_template_version_and_slot_bounds_fail(self):
        for field,value in [('language_version','future'),('source_offset',-1),('metadata_offset',64),('sha256','wrong')]:
            with self.subTest(field=field):
                self.manifest.write_text(json.dumps({**self.layout,field:value}),encoding='utf-8')
                with self.assertRaises(BuildError): self.build()
                self.assertFalse(self.output.exists())

    def test_invalid_options_and_windows_names(self):
        for steps in (0,True,1_000_000_001):
            with self.assertRaises(BuildError): self.build(max_steps=steps)
        for name in ('output.dt','CON.exe','missing/output.exe'):
            with self.assertRaises(BuildError):
                build_program('print 1.',self.root/name,template=self.template)
        with self.assertRaises(BuildError): self.build('')
        with self.assertRaises(BuildError): self.build('print "\ud800".')
        with self.assertRaises(BuildError): self.build('#!'+'é'*SOURCE_CAPACITY)

    def test_unsafe_staging_file_is_not_deleted(self):
        other=self.root/'my-source.dt'; other.write_text('keep',encoding='utf-8')
        with self.assertRaises(BuildError): self.build(staging=other)
        self.assertEqual(other.read_text(),'keep')

    def test_runtime_detects_payload_corruption_and_invalid_limits(self):
        self.build(); self.extract()
        (self.root/SOURCE_NAME).write_bytes(b'corrupt')
        with self.assertRaises(ValueError): read_program(self.root)

    def test_command_line_build_reads_bom_and_reports_syntax_errors(self):
        from contextlib import redirect_stdout, redirect_stderr
        from io import StringIO
        from deltatext.bundler import main
        source=self.root/'source.dt'
        source.write_bytes(b'\xef\xbb\xbfprint("first\r\nsecond").')
        with patch('deltatext.bundler.template_directory',return_value=self.template), redirect_stdout(StringIO()):
            self.assertEqual(main([str(source),str(self.output)]),0)
        self.assertEqual(self.extract()[0],'print("first\r\nsecond").')
        source.write_text('if true.',encoding='utf-8')
        previous=self.output.read_bytes()
        with redirect_stderr(StringIO()) as errors:
            self.assertEqual(main([str(source),str(self.output),'--overwrite']),1)
        self.assertIn('DT1003',errors.getvalue())
        self.assertNotIn('Traceback',errors.getvalue())
        self.assertEqual(self.output.read_bytes(),previous)
        self.extract()
        metadata=json.loads((self.root/METADATA_NAME).read_text())
        metadata['max_steps']=False
        (self.root/METADATA_NAME).write_text(json.dumps(metadata))
        with self.assertRaises(ValueError): read_program(self.root)
