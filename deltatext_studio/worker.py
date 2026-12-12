"""JSON-line bridge to the existing interpreter, running outside the GUI process."""

import json
import os
import sys
import time
from pathlib import Path

from deltatext.compiler import compile_source
from deltatext.errors import DeltaTextError
from deltatext.runtime import Interpreter
from deltatext.stdlib.files import FileProblem, FileService
from deltatext.diagnostics import analyze, from_error
from deltatext.bundler import BuildError, build_program


def restore_windows_streams():
    """Windowed PyInstaller apps have None streams; QProcess supplies pipe handles."""
    if os.name != "nt":
        return
    import ctypes
    import msvcrt
    from ctypes import wintypes
    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel.GetStdHandle.argtypes = [wintypes.DWORD]
    kernel.GetStdHandle.restype = wintypes.HANDLE
    for name, code, flag, mode in (("stdin", -10, os.O_RDONLY, "r"),
                                   ("stdout", -11, os.O_WRONLY, "w"),
                                   ("stderr", -12, os.O_WRONLY, "w")):
        if getattr(sys, name) is None:
            handle = kernel.GetStdHandle(code & 0xFFFFFFFF)
            if handle and handle != wintypes.HANDLE(-1).value:
                descriptor = msvcrt.open_osfhandle(handle, flag | os.O_BINARY)
                setattr(sys, name, open(descriptor, mode, encoding="utf-8", errors="replace", buffering=1))


class ProtectedFiles(FileService):
    def __init__(self, directory, protected):
        super().__init__(directory)
        self.protected = {os.path.normcase(str(Path(path).resolve())) for path in protected}

    def check_write(self, operation, filename):
        if operation not in ("read", "open") and filename and "\0" not in filename:
            try:
                path = Path(filename)
                if not path.is_absolute():
                    path = self.base_directory / path
                resolved = os.path.normcase(str(path.resolve()))
                protected = resolved in self.protected
                if not protected and path.exists():
                    for source in self.protected:
                        try:
                            if os.path.samefile(path, source):
                                protected = True
                                break
                        except OSError:
                            continue
                if protected:
                    raise FileProblem("Studio protected an open source file from being overwritten. Choose a different data filename, or change source-file protection in Settings.")
            except (OSError, ValueError) as error:
                raise FileProblem(f"Could not check this file path: {error}") from None
    def perform(self, operation, filename, content=None):
        self.check_write(operation,filename)
        return super().perform(operation, filename, content)

    def open(self,filename,mode):
        self.check_write('read' if mode.lower() in ('r','reading') else 'write',filename)
        return super().open(filename,mode)


def run_request(request, receive, emit):
    started = time.monotonic()
    filename = request.get("filename", "<Untitled.dt>")
    try:
        source = request["source"]
        if not isinstance(source, str):
            raise ValueError("The editor did not send text source.")
        if request.get('mode') == 'build':
            result = build_program(source, request['output'], filename=filename,
                                   max_steps=request.get('max_steps',100_000),
                                   template=request.get('template'), overwrite=request.get('overwrite',False),
                                   protected=request.get('protected',[]), staging=request.get('staging'), base_directory=request.get('directory'))
            emit({'kind':'diagnostics', 'items':analyze(source,filename,live=False)})
            emit({'kind':'build_result', 'result':result})
            emit({'kind':'done', 'success':True, 'seconds':time.monotonic()-started})
            return 0
        if request.get('mode') == 'analyze':
            emit({'kind': 'diagnostics', 'items': analyze(source, filename, live=request.get('live', True))})
            emit({'kind': 'done', 'success': True, 'seconds': time.monotonic() - started})
            return 0
        program = compile_source(source, filename)
        if request.get("mode") == "check":
            emit({'kind':'diagnostics', 'items':analyze(source, filename, live=False)})
            emit({"kind": "output", "text": "Syntax OK. Names, types, and files are checked when the program runs."})
        else:
            def display(value):
                if len(value) > 65_536:
                    emit({"kind": "output", "text": value[:65_536]})
                    emit({"kind": "warning", "text": "One output value was shortened to keep the console responsive."})
                else:
                    emit({"kind": "output", "text": value})

            def ask(prompt):
                emit({"kind": "input", "text": prompt[:65_536]})
                message = receive()
                if message is None:
                    raise EOFError
                if message.get("kind") != "input" or not isinstance(message.get("text"), str):
                    raise ValueError("The program input message was invalid.")
                return message["text"]

            options = dict(output_fn=display, input_fn=ask, base_directory=request.get('directory'), max_steps=request.get('max_steps', 100_000))
            if request.get('mode') == 'debug':
                from .debugger import DebugInterpreter, DebugSession
                session = DebugSession(receive, emit, request.get('breakpoints', []))
                options['input_fn'] = session.ask
                engine = DebugInterpreter(session, **options)
            else:
                engine = Interpreter(**options)
            engine.files = ProtectedFiles(request.get("directory"), request.get("protected", []))
            if request.get('module_directory'): engine.module_directory = Path(request['module_directory'])
            if request.get('asset_directory'): engine.asset_directory = Path(request['asset_directory'])
            engine.files.protect_imports = request.get('protect_imports', bool(request.get('protected')))
            engine.source_map[filename] = source
            engine.execute_program(program, filename)
        emit({"kind": "done", "success": True, "seconds": time.monotonic() - started})
        return 0
    except DeltaTextError as error:
        error_source = engine.source_map.get(error.filename, '') if 'engine' in locals() else getattr(error,'source_text',source if error.filename == filename else '')
        emit({"kind": "error", "text": str(error), "line": error.line,
              "column": error.column, "filename": error.filename,
              'source':error_source,
              'diagnostic': from_error(error, error_source).to_dict()})
    except BuildError as error:
        emit({'kind':'error', 'category':'build', 'code':'BT1001', 'text':'Build failed: '+str(error),
              'filename':filename, 'line':1, 'column':1})
    except Exception as error:
        emit({"kind": "error", "text": f"DeltaText Studio could not complete this run.\n{type(error).__name__}: {error}",
              "filename": filename, "line": 1, "column": 1})
    emit({"kind": "done", "success": False, "seconds": time.monotonic() - started})
    return 1


def main():
    restore_windows_streams()
    if sys.stdin is None or sys.stdout is None:
        return 2

    def receive():
        line = sys.stdin.readline()
        return json.loads(line) if line else None

    def emit(event):
        sys.stdout.write(json.dumps(event, ensure_ascii=True) + "\n")
        sys.stdout.flush()

    try:
        request = receive()
        if not isinstance(request, dict):
            return 2
        return run_request(request, receive, emit)
    except (OSError, ValueError, TypeError):
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
