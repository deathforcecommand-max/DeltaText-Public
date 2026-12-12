"""Debounced syntax analysis in a separate, cancellable process."""

from PySide6.QtCore import QObject, QTimer, Signal
from .execution import ProgramRunner


class LiveChecker(QObject):
    result = Signal(object, str, list)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.runner = ProgramRunner(self)
        self.runner.event_received.connect(self.handle_event)
        self.runner.finished.connect(lambda _: self.launch_pending())
        self.timer = QTimer(self)
        self.timer.setSingleShot(True)
        self.timer.setInterval(450)
        self.timer.timeout.connect(self.launch_pending)
        self.pending = None
        self.current = None

    def schedule(self, editor, text, filename, directory):
        self.pending = (editor, text, filename, directory)
        self.timer.start()
        if self.runner.active:
            self.runner.stop()

    def launch_pending(self):
        if self.timer.isActive() or self.runner.active or self.pending is None:
            return
        self.current, self.pending = self.pending, None
        editor, text, filename, directory = self.current
        self.runner.start({'mode':'analyze', 'live':True, 'source':text, 'filename':filename, 'directory':str(directory)})

    def handle_event(self, event):
        if event.get('kind') == 'diagnostics' and self.current:
            editor, text, _, _ = self.current
            self.result.emit(editor, text, event['items'])

    def shutdown(self):
        self.timer.stop()
        self.pending = None
        self.runner.shutdown()
