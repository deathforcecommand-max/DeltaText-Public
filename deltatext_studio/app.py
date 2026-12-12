"""Application entry point, deliberately independent of the core CLI."""

import os
import sys
import traceback
from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtGui import QFont, QFontDatabase, QIcon
from PySide6.QtWidgets import QApplication, QMessageBox

from .hub import LibraryHub
from .reporting import DiagnosticLog


def main():
    smoke_report = None
    if "--smoke-test" in sys.argv:
        index = sys.argv.index("--smoke-test")
        if index + 1 >= len(sys.argv):
            return 2
        smoke_report = Path(sys.argv[index + 1]).resolve()
        os.environ["DELTATEXT_STUDIO_SETTINGS"] = str(smoke_report.parent / "smoke-preferences.json")
    application = QApplication.instance() or QApplication(sys.argv)
    application.setApplicationName("DeltaText Studio")
    application.setOrganizationName("DeltaText")
    if os.name == "nt" and not QFontDatabase.families():
        # Qt's offscreen test platform has no system font database on Windows.
        # Load installed fonts in place; do not redistribute Windows font files.
        for font in ("segoeui.ttf", "consola.ttf"):
            QFontDatabase.addApplicationFont(str(Path(os.environ.get("SystemRoot", "C:/Windows")) / "Fonts" / font))
    application.setStyle("Fusion")
    application.setFont(QFont("Segoe UI", 10))
    application.styleHints().setColorScheme(Qt.ColorScheme.Dark)
    root = Path(__file__).resolve().parents[1]
    application.setWindowIcon(QIcon(str(root / "studio-assets" / "studio.png")))
    window = LibraryHub()
    window.diagnostic_log = DiagnosticLog()
    application.aboutToQuit.connect(window.shutdown)

    def report_unhandled(error_type, error, trace):
        try:
            path = window.settings_store.path.with_name("studio-error.log")
            path.parent.mkdir(parents=True, exist_ok=True)
            window.diagnostic_log.record_exception(error_type, trace)
            path.write_text(window.diagnostic_log.report(), encoding="utf-8")
            details = f"Details were saved in {path}."
        except OSError:
            details = "The error log could not be saved."
        QMessageBox.critical(window, "Studio encountered an error",
                             f"{error_type.__name__}: {error}\n\nYour editor remains open. Save your work.\n{details}")

    sys.excepthook = report_unhandled
    if smoke_report:
        window.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating, True)
        window.setWindowFlag(Qt.WindowType.WindowDoesNotAcceptFocus, True)
    window.show()
    if smoke_report:
        from .smoke import StudioSmokeTest
        from .hub_smoke import check_hub
        try:
            application.processEvents()
            window.grab().save(str(smoke_report.with_name(smoke_report.stem+'-hub.png')))
            studio = check_hub(window)
        except Exception:
            smoke_report.write_text(__import__('json').dumps({'success':False,'error':traceback.format_exc()}),encoding='utf-8')
            window.shutdown(); return 1
        window.smoke_test = StudioSmokeTest(application, studio, smoke_report)
        window.smoke_test.checks.append({'name':'library hub','passed':True})
        window.smoke_test.start()
    else:
        for argument in sys.argv[1:]:
            path = Path(argument)
            if path.is_file() and path.suffix.lower() == ".dt":
                if window.studio is None: window.open_path(path,'file')
                else: window.studio.open_file(path)
    return application.exec()
