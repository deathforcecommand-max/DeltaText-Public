"""Export an unsigned Windows runtime template without invoking a compiler.

The release builder reserves two uncompressed data slots in PyInstaller's
archive. Only those fixed-size slots change; no archive layout is rewritten.
The template's complete digest and slot bounds are checked before every build.
"""

import hashlib
import json
import os
import shutil
import sys
import tempfile
from pathlib import Path

from . import __version__
from .compiler import compile_source
from .standalone import FORMAT, SOURCE_CAPACITY, METADATA_CAPACITY


class BuildError(ValueError):
    pass


def template_directory():
    root = Path(__file__).resolve().parents[1]
    return root / 'program-runtime' if getattr(sys, 'frozen', False) else root / 'build' / 'program-runtime'


def load_template(directory=None):
    directory = Path(directory or template_directory())
    executable = directory / 'DeltaText Runtime.exe'
    try:
        manifest_bytes = (directory / 'template.json').read_bytes()
        if len(manifest_bytes) > 16_384:
            raise BuildError('The runtime template information is too large.')
        data = json.loads(manifest_bytes)
        if not isinstance(data, dict) or data.get('format') != FORMAT or data.get('language_version') != __version__:
            raise BuildError('The runtime template needs rebuilding for this DeltaText version.')
        size = executable.stat().st_size
        if size != data.get('bytes') or size > 200 * 1024 * 1024:
            raise BuildError('The runtime template size is invalid.')
        with executable.open('rb') as stream:
            if stream.read(2) != b'MZ':
                raise BuildError('The runtime template is not a Windows executable.')
            stream.seek(0)
            digest = hashlib.file_digest(stream, 'sha256').hexdigest()
        if digest != data.get('sha256'):
            raise BuildError('The runtime template failed its integrity check. Rebuild or reinstall Studio.')
        intervals = []
        for key, capacity in (('source', SOURCE_CAPACITY), ('metadata', METADATA_CAPACITY)):
            at = data.get(key + '_offset')
            if type(at) is not int or not 2 <= at <= size - capacity:
                raise BuildError('The runtime template has an invalid data slot.')
            intervals.append((at, at + capacity))
        if max(intervals[0][0], intervals[1][0]) < min(intervals[0][1], intervals[1][1]):
            raise BuildError('The runtime template data slots overlap.')
        return executable, data
    except BuildError:
        raise
    except (OSError, ValueError, TypeError) as error:
        raise BuildError('The program runtime is unavailable. Build it with build_program_runtime.py, or use the complete Studio release.') from error


def same_path(left, right):
    if Path(left).resolve() == Path(right).resolve():
        return True
    try:
        return os.path.samefile(left, right)
    except OSError:
        return False


def collect_modules(source, filename, directory):
    """Bundle literal imports without running any program instruction."""
    from dataclasses import fields, is_dataclass
    from .nodes import Import
    origin = Path(directory).resolve()
    pending = [(source, filename, origin)]
    modules = {}
    total = len(source.encode('utf-8'))
    while pending:
        text, name, base = pending.pop()
        from .errors import DeltaTextError
        try: objects = list(compile_source(text, name))
        except DeltaTextError as error:
            error.source_text = text
            raise
        while objects:
            node = objects.pop()
            if isinstance(node, Import) and node.user_file:
                relative = Path(node.module)
                path = (base / relative).resolve()
                if relative.is_absolute() or not path.is_relative_to(origin):
                    raise BuildError('Portable exports need relative .dt imports inside the main program folder. Move this module into that folder: '+node.module)
                key = path.relative_to(origin).as_posix()
                if key in modules: continue
                if len(modules) >= 128: raise BuildError('Export supports at most 128 source modules.')
                try:
                    with path.open('r', encoding='utf-8-sig', newline='') as stream:
                        content = stream.read(SOURCE_CAPACITY+1)
                except (OSError, UnicodeError) as error:
                    raise BuildError(f'Could not read imported module {node.module}: {error}') from error
                total += len(content.encode('utf-8'))
                if total > SOURCE_CAPACITY: raise BuildError('The main program and all modules exceed the 5 MB source limit.')
                modules[key] = content
                pending.append((content, key, path.parent))
            elif isinstance(node, (list, tuple)):
                objects.extend(node)
            elif is_dataclass(node):
                objects.extend(getattr(node, field.name) for field in fields(node) if field.name != 'token')
    return modules


def build_program(source, output, *, filename='main.dt', max_steps=100_000,
                  template=None, overwrite=False, protected=(), staging=None, base_directory=None):
    if os.name != 'nt':
        raise BuildError('This release exports Windows executables on Windows.')
    if not isinstance(source, str):
        raise BuildError('The program source must be text.')
    try:
        encoded = source.encode('utf-8')
    except UnicodeError as error:
        raise BuildError('The program contains text that cannot be encoded as UTF-8.') from error
    if not 1 <= len(encoded) <= SOURCE_CAPACITY:
        raise BuildError('Build a nonempty program no larger than 5 MB of UTF-8 source.')
    if type(max_steps) is not int or not 1 <= max_steps <= 1_000_000_000:
        raise BuildError('The execution limit must be between 1 and 1,000,000,000 steps.')
    # Parse the entire snapshot before opening any destination. Never execute it.
    compile_source(source, filename)
    directory = Path(base_directory) if base_directory is not None else Path(filename).absolute().parent
    modules = collect_modules(source, filename, directory)
    if modules:
        encoded = json.dumps({'main':source, 'modules':modules}, ensure_ascii=False).encode('utf-8')
        if len(encoded) > SOURCE_CAPACITY: raise BuildError('The encoded program and modules exceed the 5 MB export limit.')
    runtime, layout = load_template(template)
    output = Path(output).absolute()
    if output.suffix.lower() != '.exe' or not output.parent.is_dir():
        raise BuildError('Choose an .exe filename inside an existing folder.')
    if output.is_symlink() or output.is_dir():
        raise BuildError('Choose a regular output file, not a folder or symbolic link.')
    reserved = {'con', 'prn', 'aux', 'nul', *(f'com{i}' for i in range(1,10)), *(f'lpt{i}' for i in range(1,10))}
    if output.name.split('.')[0].lower() in reserved:
        raise BuildError('That filename is reserved by Windows. Choose another name.')
    for path in (runtime, Path(runtime).with_name('template.json'), *protected):
        if same_path(output, path):
            raise BuildError('The output would replace a protected source, application, or runtime file. Choose another filename.')
    if output.exists() and not overwrite:
        raise BuildError('That executable already exists. Choose another filename or confirm replacement.')
    metadata = json.dumps({'format':FORMAT, 'language_version':__version__,
                           'filename':Path(filename).name, 'source_bytes':len(encoded),
                           'sha256':hashlib.sha256(encoded).hexdigest(), 'max_steps':max_steps,
                           'payload_kind':'modules-1' if modules else 'source'},
                          ensure_ascii=True).encode('utf-8')
    if len(metadata) > METADATA_CAPACITY or len(Path(filename).name) > 255:
        raise BuildError('The source filename is too long.')
    temporary = None
    try:
        if staging is None:
            descriptor, name = tempfile.mkstemp(prefix='.deltatext-build-', suffix='.part', dir=output.parent)
            os.close(descriptor)
            temporary = Path(name)
        else:
            candidate = Path(staging).absolute()
            if candidate.parent != output.parent or not candidate.name.startswith('.deltatext-build-') or candidate.suffix != '.part':
                raise BuildError('The temporary build path is invalid.')
            if (candidate.is_symlink() or not candidate.is_file() or candidate.stat().st_size != 0
                    or candidate.stat().st_nlink != 1 or same_path(candidate, output)):
                raise BuildError('The temporary build file is unsafe.')
            temporary = candidate
        shutil.copyfile(runtime, temporary)
        with temporary.open('r+b') as stream:
            stream.seek(layout['source_offset'])
            stream.write(encoded)
            stream.seek(layout['metadata_offset'])
            stream.write(metadata.ljust(METADATA_CAPACITY, b' '))
            stream.flush()
            os.fsync(stream.fileno())
        with temporary.open('rb') as stream:
            digest = hashlib.file_digest(stream, 'sha256').hexdigest()
        size = temporary.stat().st_size
        if overwrite:
            os.replace(temporary, output)
        else:
            # Windows rename is atomic and refuses an existing destination.
            os.rename(temporary, output)
        return {'path':str(output), 'bytes':size, 'sha256':digest}
    except OSError as error:
        raise BuildError(f'Could not create the executable: {error}. The previous output was kept if replacement failed.') from error
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)


def main(argv=None):
    import argparse
    parser = argparse.ArgumentParser(description='Build a Windows executable containing a DeltaText program and runtime.')
    parser.add_argument('source', type=Path)
    parser.add_argument('output', type=Path)
    parser.add_argument('--max-steps', type=int, default=100_000)
    parser.add_argument('--overwrite', action='store_true')
    arguments = parser.parse_args(argv)
    try:
        with arguments.source.open('r', encoding='utf-8-sig', newline='') as stream:
            source = stream.read(SOURCE_CAPACITY + 1)
        result = build_program(source, arguments.output, filename=arguments.source.name, base_directory=arguments.source.resolve().parent,
                               max_steps=arguments.max_steps, overwrite=arguments.overwrite,
                               protected=[arguments.source, sys.executable])
        print('Built ' + result['path'])
        return 0
    except (ValueError, OSError, UnicodeError) as error:
        print(error, file=sys.stderr)
        return 1
    except Exception as error:
        from .errors import DeltaTextError
        if isinstance(error, DeltaTextError):
            print(error, file=sys.stderr)
            return 1
        raise


if __name__ == '__main__':
    raise SystemExit(main())
