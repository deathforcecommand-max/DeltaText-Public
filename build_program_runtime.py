"""Developer-only: build and verify the pinned generic Windows program runtime."""

import importlib.metadata
import json
import os
import subprocess
import sys
from pathlib import Path

from build_studio import ROOT, build_environment, collect_notices
from deltatext import __version__
from deltatext.catalog import factory_modules
from deltatext.standalone import FORMAT, SOURCE_NAME, METADATA_NAME, SOURCE_CAPACITY, METADATA_CAPACITY


def build_runtime():
    if os.name != 'nt':
        raise RuntimeError('Build the Windows runtime on Windows.')
    if importlib.metadata.version('PyInstaller') != '6.22.3':
        raise RuntimeError('Runtime template generation is tested with PyInstaller 6.22.3. Use studio-requirements.txt.')
    directory = ROOT / 'build' / 'program-runtime'
    inputs = ROOT / 'build' / 'program-runtime-inputs'
    directory.mkdir(parents=True, exist_ok=True)
    inputs.mkdir(parents=True, exist_ok=True)
    (inputs / SOURCE_NAME).write_bytes(b'\0' * SOURCE_CAPACITY)
    (inputs / METADATA_NAME).write_bytes(b'{}'.ljust(METADATA_CAPACITY, b' '))
    distribution = importlib.metadata.distribution('PyInstaller')
    license_file = next(distribution.locate_file(file) for file in distribution.files
                        if str(file).replace('\\','/').endswith('licenses/COPYING.txt'))
    notices = ('DeltaText program runtime '+__version__+'\n\n'
               + (Path(sys.base_prefix)/'LICENSE.txt').read_text(encoding='utf-8')
               + '\n\nPyInstaller bootloader and distribution terms\n\n'
               + Path(license_file).read_text(encoding='utf-8'))
    for notice in sorted(collect_notices().rglob('*')):
        if notice.is_file():
            notices += '\n\n'+str(notice.relative_to(ROOT/'build'/'third-party-notices'))+'\n\n'+notice.read_text(encoding='utf-8',errors='replace')
    (inputs/'program-licenses.txt').write_text(notices,encoding='utf-8')
    spec = inputs / 'runtime.spec'
    spec.write_text(
        'a = Analysis(' + repr([str(ROOT / 'program_launcher.py')])
        + ', pathex=' + repr([str(ROOT)])
        + ', datas=' + repr([(str(inputs / SOURCE_NAME), '.'), (str(inputs / METADATA_NAME), '.'),
                            (str(inputs/'program-licenses.txt'), '.')])
        + ', excludes=["tkinter", "PySide6.QtWebEngineCore", "PySide6.QtWebEngineWidgets", "PySide6.QtWebEngineQuick"], binaries=[], hiddenimports='+repr(factory_modules())+')\n'
        + 'pyz = PYZ(a.pure)\n'
        + 'exe = EXE(pyz, a.scripts, a.binaries, a.datas, [], name="DeltaText Runtime", console=True, '
        + 'cdict={"BINARY":True,"EXTENSION":True,"DATA":False,"PYSOURCE":True,"PYMODULE":True,"PYZ":False}, '
        + 'strip=False, upx=False)\n', encoding='utf-8')
    subprocess.run([sys.executable, '-m', 'PyInstaller', '--noconfirm', '--clean',
                    '--workpath', str(ROOT / 'build' / 'program-runtime-work'),
                    '--distpath', str(directory), str(spec)], cwd=ROOT, env=build_environment(), check=True)
    # Read the pinned packager's own index once, during release preparation.
    # Studio does not parse or rewrite this private archive format at export.
    from PyInstaller.archive.readers import CArchiveReader
    import hashlib
    executable = directory / 'DeltaText Runtime.exe'
    reader = CArchiveReader(str(executable))
    manifest = {'format':FORMAT, 'language_version':__version__, 'packager_version':'6.22.3',
                'bytes':executable.stat().st_size, 'sha256':hashlib.sha256(executable.read_bytes()).hexdigest()}
    for key, name, capacity in (('source', SOURCE_NAME, SOURCE_CAPACITY), ('metadata', METADATA_NAME, METADATA_CAPACITY)):
        offset, length, unpacked, compressed, kind = reader.toc[name]
        if (length, unpacked, compressed) != (capacity, capacity, 0) or kind not in ('x', 'b'):
            raise RuntimeError('The runtime data slots are not fixed-size, uncompressed data. Export disabled.')
        manifest[key + '_offset'] = reader._start_offset + offset
    (directory / 'template.json').write_text(json.dumps(manifest, indent=2)+'\n', encoding='utf-8')
    from verify_program_exe import verify
    verify(directory)
    return directory


if __name__ == '__main__':
    print('Verified program runtime: ' + str(build_runtime()))
