"""Local diagnostics that intentionally never store source, paths, or raw messages."""

import json
import platform
import traceback
from collections import deque
from datetime import datetime, timezone

from deltatext import __version__ as language_version
from . import __version__ as studio_version


class DiagnosticLog:
    def __init__(self):
        self.events = deque(maxlen=100)

    def record(self, kind, code=''):
        # Callers supply fixed event categories and diagnostic IDs, never source
        # text, filenames, exception messages, variable values, or input answers.
        self.events.append({'time':datetime.now(timezone.utc).isoformat(), 'event':kind, 'code':code})

    def record_exception(self, error_type, trace):
        frames = traceback.extract_tb(trace) if trace else []
        stack = []
        for frame in frames[-12:]:
            path = frame.filename.replace('\\','/')
            internal = '/deltatext_studio/' in path or '/deltatext/' in path
            stack.append({'module':path.rsplit('/',1)[-1] if internal else '<runtime>',
                          'line':frame.lineno, 'function':frame.name if internal else '<runtime>'})
        self.events.append({'time':datetime.now(timezone.utc).isoformat(), 'event':'internal_error',
                            'exception':error_type.__name__, 'stack':stack})

    def report(self):
        return json.dumps({'language_version':language_version, 'studio_version':studio_version,
                           'operating_system':platform.system(), 'os_release':platform.release(),
                           'python_version':platform.python_version(),
                           'privacy':'No source code, file paths, variable values, credentials, or raw exception messages are collected.',
                           'events':list(self.events)}, indent=2)
