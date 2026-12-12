"""Console entry point for programs exported by Studio; no GUI dependencies."""

import hashlib
import json
import os
import sys
from pathlib import Path

from . import __version__
from .errors import DeltaTextError
from .runtime import Interpreter


FORMAT = 'deltatext-program-1'
SOURCE_NAME = 'deltatext-program.bin'
METADATA_NAME = 'deltatext-program.json'
SOURCE_CAPACITY = 5 * 1024 * 1024
METADATA_CAPACITY = 4096


def read_program(directory):
    directory = Path(directory)
    with (directory / METADATA_NAME).open('rb') as stream:
        raw = stream.read(METADATA_CAPACITY + 1)
    if len(raw) > METADATA_CAPACITY:
        raise ValueError('The embedded program information is too large.')
    metadata = json.loads(raw)
    if not isinstance(metadata, dict) or metadata.get('format') != FORMAT:
        raise ValueError('This executable does not contain a supported DeltaText program.')
    size, steps = metadata.get('source_bytes'), metadata.get('max_steps')
    if type(size) is not int or not 1 <= size <= SOURCE_CAPACITY:
        raise ValueError('The embedded program is missing or damaged.')
    if type(steps) is not int or not 1 <= steps <= 1_000_000_000:
        raise ValueError('The embedded execution limit is invalid.')
    if metadata.get('language_version') != __version__:
        raise ValueError('The program and runtime versions do not match.')
    name = metadata.get('filename')
    if not isinstance(name, str) or not name or len(name) > 255 or '/' in name or '\\' in name:
        raise ValueError('The embedded source filename is invalid.')
    with (directory / SOURCE_NAME).open('rb') as stream:
        source = stream.read(size)
    if len(source) != size or hashlib.sha256(source).hexdigest() != metadata.get('sha256'):
        raise ValueError('The embedded program failed its integrity check. Rebuild this executable.')
    source = source.decode('utf-8')
    kind = metadata.get('payload_kind', 'source')
    if kind == 'modules-1':
        bundle = json.loads(source)
        if not isinstance(bundle,dict) or not isinstance(bundle.get('main'),str) or not isinstance(bundle.get('modules'),dict):
            raise ValueError('The embedded module bundle is invalid.')
        modules = bundle['modules']
        if len(modules)>128: raise ValueError('Too many embedded modules.')
        for name, text in modules.items():
            if (not isinstance(name,str) or not isinstance(text,str) or Path(name).is_absolute()
                    or '..' in Path(name).parts or Path(name).suffix.lower() != '.dt'):
                raise ValueError('An embedded module name or source is invalid.')
        source = bundle['main']; metadata['modules'] = modules
    elif kind != 'source': raise ValueError('The embedded program format is unsupported.')
    return source, metadata


def owns_console():
    """A one-file bootloader and its child share a new double-click console."""
    if os.name != 'nt' or not sys.stdin or not sys.stdin.isatty() or not sys.stdout or not sys.stdout.isatty():
        return False
    import ctypes
    processes = (ctypes.c_ulong * 4)()
    count = ctypes.windll.kernel32.GetConsoleProcessList(processes, 4)
    return 0 < count <= 2


def main():
    pause = '--no-pause' not in sys.argv and owns_console()
    status = 1
    try:
        for stream in (sys.stdin, sys.stdout, sys.stderr):
            if hasattr(stream, 'reconfigure'):
                stream.reconfigure(encoding='utf-8', errors='backslashreplace')
        if hasattr(sys, 'set_int_max_str_digits'):
            sys.set_int_max_str_digits(4300)
        directory = Path(__file__).resolve().parents[1]
        if '--licenses' in sys.argv:
            print((directory/'program-licenses.txt').read_text(encoding='utf-8'))
        else:
            source, metadata = read_program(directory)
            Interpreter(base_directory=Path(sys.executable).resolve().parent,
                        embedded_modules=metadata.get('modules'),
                        max_steps=metadata['max_steps']).run(source, metadata['filename'])
        status = 0
    except DeltaTextError as error:
        print(error, file=sys.stderr)
    except KeyboardInterrupt:
        print('Execution cancelled.', file=sys.stderr)
        status = 130
    except (OSError, ValueError, UnicodeError) as error:
        print(f'DeltaText could not run this executable: {error}', file=sys.stderr)
    except Exception as error:
        print(f'DeltaText encountered an internal error ({type(error).__name__}).', file=sys.stderr)
    if pause:
        try:
            input('\nPress Enter to close…')
        except (EOFError, KeyboardInterrupt, OSError):
            pass
    return status
