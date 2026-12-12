import json
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path

from PySide6.QtTest import QTest

from deltatext_studio.execution import ProgramRunner, ROOT
from studio_tests.test_stage1 import APP


def wait_until(condition, seconds=8):
    start = time.monotonic()
    while not condition() and time.monotonic() - start < seconds:
        APP.processEvents()
        QTest.qWait(10)
    if not condition():
        raise AssertionError("The asynchronous operation did not finish in time.")


class ExecutionTests(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.addCleanup(self.folder.cleanup)
        self.events = []
        self.runner = ProgramRunner()
        self.runner.event_received.connect(self.events.append)
        self.addCleanup(self.runner.shutdown)

    def request(self, source, **options):
        return {"source": source, "filename": "example.dt", "directory": self.folder.name, **options}

    def test_real_interpreter_output(self):
        self.runner.start(self.request("pset limit to 3. set value to 0. repeat limit times. let value to value plus 1. end repeat. if value == 3. print text ready end text, value. end if."))
        wait_until(lambda: not self.runner.active)
        self.assertIn({"kind": "output", "text": "ready 3"}, self.events)
        self.assertTrue(next(item for item in self.events if item["kind"] == "done")["success"])

    def test_interactive_input_without_blocking_ui(self):
        self.runner.start(self.request("ask text Name? end text, store in name. print text Hello end text, name."))
        wait_until(lambda: any(item["kind"] == "input" for item in self.events))
        self.assertTrue(self.runner.active)
        self.runner.send_input("Marcus 世界")
        wait_until(lambda: not self.runner.active)
        self.assertIn({"kind": "output", "text": "Hello Marcus 世界"}, self.events)

    def test_stop_empty_infinite_loop_and_input_wait(self):
        for source in ("while true. end while.", "ask text Wait end text, store in value."):
            self.events.clear()
            self.runner.start(self.request(source, max_steps=1_000_000_000))
            wait_until(lambda: self.runner.process.processId() != 0)
            QTest.qWait(100)
            self.runner.stop()
            wait_until(lambda: not self.runner.active)
            self.assertTrue(any(item.get("text") == "Program stopped." for item in self.events))

    def test_source_error_has_structured_navigation_location(self):
        self.runner.start(self.request("#! header\nprint 1 divide 0."))
        wait_until(lambda: not self.runner.active)
        error = next(item for item in self.events if item["kind"] == "error")
        self.assertEqual((error["line"], error["filename"]), (2, "example.dt"))

    def test_file_io_and_open_source_protection(self):
        source_path = Path(self.folder.name).resolve() / "main.dt"
        source_path.write_text("print 1.")
        source = "write text data end text to file text result.txt end text. read file text result.txt end text, store in value. print value."
        self.runner.start(self.request(source))
        wait_until(lambda: not self.runner.active)
        self.assertEqual((source_path.parent / "result.txt").read_text(), "data")
        self.events.clear()
        self.runner.start(self.request("write text overwrite end text to file text main.dt end text.", protected=[str(source_path)]))
        wait_until(lambda: not self.runner.active)
        self.assertEqual(source_path.read_text(), "print 1.")
        self.assertTrue(any("protected" in item.get("text", "") for item in self.events))

    def test_syntax_check_does_not_execute(self):
        self.runner.start(self.request("write text x end text to file text should-not-exist.txt end text.", mode="check"))
        wait_until(lambda: not self.runner.active)
        self.assertFalse((Path(self.folder.name).resolve() / "should-not-exist.txt").exists())

    def test_double_start_is_rejected(self):
        self.runner.start(self.request("while true. end while.", max_steps=1_000_000_000))
        with self.assertRaises(RuntimeError):
            self.runner.start(self.request("print 1."))

    def test_worker_line_protocol_with_piped_input(self):
        request = self.request("ask text Name? end text, store in name. print name.")
        payload = json.dumps(request) + "\n" + json.dumps({"kind": "input", "text": "Delta"}) + "\n"
        result = subprocess.run([sys.executable, str(ROOT / "studio_launcher.py"), "--worker"],
                                input=payload, capture_output=True, text=True, encoding="utf-8", timeout=10)
        self.assertEqual(result.returncode, 0, result.stderr)
        events = [json.loads(line) for line in result.stdout.splitlines()]
        self.assertIn({"kind": "output", "text": "Delta"}, events)
