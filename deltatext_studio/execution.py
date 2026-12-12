"""Asynchronous QProcess controller; the editor never waits for program input."""

import json
import sys
import os
import tempfile
from pathlib import Path

from PySide6.QtCore import QObject, QProcess, QProcessEnvironment, QTimer, Signal


ROOT = Path(__file__).resolve().parents[1]


class ProgramRunner(QObject):
    event_received = Signal(dict)
    running_changed = Signal(bool)
    finished = Signal(int)

    def __init__(self, parent=None, command=None):
        super().__init__(parent)
        self.process = QProcess(self)
        self.process.readyReadStandardOutput.connect(self.read_events)
        self.process.readyReadStandardError.connect(self.read_stderr)
        self.process.started.connect(self.send_request)
        self.process.finished.connect(self.process_finished)
        self.process.errorOccurred.connect(self.process_error)
        self.command = command
        self.active = False
        self.stopped = False
        self.saw_done = False
        self.request = None
        self.finish_code = None
        self.build_staging = None

    def start_build(self, request):
        if self.active:
            raise RuntimeError('A program or build is already running.')
        output = Path(request['output']).absolute()
        descriptor, name = tempfile.mkstemp(prefix='.deltatext-build-', suffix='.part', dir=output.parent)
        os.close(descriptor)
        self.build_staging = Path(name)
        try:
            self.start({**request, 'mode':'build', 'staging':name})
        except Exception:
            self.cleanup_build()
            raise

    def cleanup_build(self):
        if self.build_staging is not None:
            try:
                self.build_staging.unlink(missing_ok=True)
            except OSError:
                self.event_received.emit({'kind':'warning', 'text':'A temporary .deltatext-build-*.part file could not be removed from the output folder.'})
            self.build_staging = None

    def start(self, request):
        if self.active:
            raise RuntimeError("A program is already running.")
        self.request = request
        self.finish_code = None
        self.active, self.stopped, self.saw_done = True, False, False
        environment = QProcessEnvironment.systemEnvironment()
        environment.insert("PYTHONIOENCODING", "utf-8")
        environment.insert("PYTHONINTMAXSTRDIGITS", "4300")
        self.process.setProcessEnvironment(environment)
        if self.command:
            executable, *arguments = self.command
        elif getattr(sys, "frozen", False):
            executable, arguments = sys.executable, ["--worker"]
        else:
            executable, arguments = sys.executable, ["-u", str(ROOT / "studio_launcher.py"), "--worker"]
        self.process.setProgram(str(executable))
        self.process.setArguments(arguments)
        self.process.setWorkingDirectory(str(request["directory"]))
        self.running_changed.emit(True)
        self.process.start()

    def send_request(self):
        self.write_message(self.request)

    def write_message(self, message):
        self.process.write((json.dumps(message, ensure_ascii=True) + "\n").encode("utf-8"))

    def send_input(self, text):
        if self.active:
            self.write_message({"kind": "input", "text": text})

    def debug_command(self, action, **values):
        if self.active:
            self.write_message({'kind':'debug', 'action':action, **values})

    def read_events(self):
        if not self.active:
            return
        for _ in range(200):
            if not self.process.canReadLine():
                if self.process.bytesAvailable() > 2_000_000:
                    self.event_received.emit({"kind": "error", "text": "The worker sent an oversized output message."})
                    self.stop()
                if self.finish_code is not None:
                    self.finalize_process()
                return
            data = bytes(self.process.readLine())
            try:
                event = json.loads(data)
                if not isinstance(event, dict) or "kind" not in event:
                    raise ValueError
            except (ValueError, UnicodeError):
                self.event_received.emit({"kind": "error", "text": "The program worker returned an invalid message."})
                self.stop()
                return
            if event["kind"] == "done":
                self.saw_done = True
            self.event_received.emit(event)
        QTimer.singleShot(0, self.read_events)

    def read_stderr(self):
        message = bytes(self.process.readAllStandardError()).decode("utf-8", errors="replace")
        if message.strip():
            self.event_received.emit({"kind": "warning", "text": message[:65_536]})

    def stop(self):
        if self.active:
            self.stopped = True
            self.process.kill()

    def process_error(self, error):
        if error == QProcess.ProcessError.FailedToStart:
            self.event_received.emit({"kind": "error", "text": "Could not start the interpreter worker: " + self.process.errorString()})
            self.complete(-1)

    def process_finished(self, code, _status):
        self.finish_code = code
        self.read_events()

    def finalize_process(self):
        self.read_stderr()
        if self.stopped:
            text = 'Build cancelled.' if self.request.get('mode') == 'build' else 'Program stopped.'
            self.event_received.emit({"kind": "warning", "text": text})
        elif not self.saw_done:
            self.event_received.emit({"kind": "error", "text": "The interpreter worker ended unexpectedly. Your editor remains open."})
        self.complete(self.finish_code)

    def complete(self, code):
        if self.active:
            self.cleanup_build()
            self.active = False
            self.running_changed.emit(False)
            self.finished.emit(code)

    def shutdown(self):
        if self.active:
            self.stop()
            self.process.waitForFinished(2000)
            self.complete(-1)
