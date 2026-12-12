"""Build the Windows single-file desktop application after its test gates pass."""

import argparse
import importlib.metadata
import os
import struct
import subprocess
import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parent


def build_environment():
    environment = dict(os.environ)
    windows = Path(os.environ.get("SystemRoot", "C:/Windows"))
    # An unrelated program's ICU DLL in PATH can override the native Windows
    # ICU expected by Qt. Resolve dependencies only from Python, Qt's own hook
    # directories, and Windows. Keep the build cache inside this workspace.
    environment["PATH"] = os.pathsep.join(map(str, (Path(sys.executable).parent,
                                                    Path(sys.base_prefix), windows / "System32", windows)))
    environment["PYINSTALLER_CONFIG_DIR"] = str(ROOT / "build" / "pyinstaller-cache")
    for key in ("QT_PLUGIN_PATH", "QT_QPA_PLATFORM_PLUGIN_PATH", "PYTHONPATH"):
        environment.pop(key, None)
    return environment


def create_icons():
    from PySide6.QtCore import QPointF, QRectF
    from PySide6.QtGui import QColor, QImage, QPainter, QPen, QPolygonF
    directory = ROOT / "studio-assets"
    directory.mkdir(exist_ok=True)
    image = QImage(256, 256, QImage.Format.Format_ARGB32)
    image.fill(QColor("#080E0A"))
    painter = QPainter(image)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    painter.setPen(QPen(QColor("#284630"), 6))
    painter.setBrush(QColor("#101D13"))
    painter.drawRoundedRect(QRectF(10, 10, 236, 236), 30, 30)
    painter.setPen(QPen(QColor("#80FF36"), 11))
    painter.setBrush(QColor("#13271A"))
    painter.drawPolygon(QPolygonF([QPointF(128, 43), QPointF(43, 204), QPointF(213, 204)]))
    painter.setPen(QPen(QColor("#C5CCD1"), 7))
    painter.drawLine(QPointF(100, 162), QPointF(156, 162))
    painter.end()
    png = directory / "studio.png"
    if not image.save(str(png)):
        raise RuntimeError("The application icon could not be generated.")
    payload = png.read_bytes()
    icon = directory / "studio.ico"
    icon.write_bytes(struct.pack("<HHH", 0, 1, 1) +
                     struct.pack("<BBBBHHII", 0, 0, 0, 0, 1, 32, len(payload), 22) + payload)
    return icon


def collect_notices():
    directory = ROOT / "build" / "third-party-notices"
    directory.mkdir(parents=True, exist_ok=True)
    for package in ("PySide6-Essentials", "PySide6-Addons", "shiboken6"):
        distribution = importlib.metadata.distribution(package)
        for file in distribution.files or ():
            if ".dist-info/licenses/" in str(file).replace("\\", "/"):
                source = Path(distribution.locate_file(file))
                if source.is_file():
                    target = directory / package / Path(str(file)).name
                    target.parent.mkdir(parents=True, exist_ok=True)
                    target.write_bytes(source.read_bytes())
    return directory




def main():
    parser = argparse.ArgumentParser(description="Build DeltaText Studio.exe for Windows.")
    parser.add_argument("--skip-tests", action="store_true", help="development only: use already verified test results")
    parser.add_argument('--output-directory', type=Path, default=ROOT/'dist', help='where to place the Studio EXE')
    arguments = parser.parse_args()
    if os.name != "nt":
        parser.error("Build the Windows executable on Windows.")
    if not arguments.skip_tests:
        for folder in ("tests", "studio_tests"):
            subprocess.run([sys.executable, "-m", "unittest", "discover", "-s", folder, "-v"], cwd=ROOT, check=True)
    icon = create_icons()
    from build_program_runtime import build_runtime
    runtime = build_runtime()
    notices = collect_notices()
    command = [sys.executable, "-m", "PyInstaller", "--noconfirm", "--clean", "--onefile", "--windowed",
               "--name", "DeltaText Studio", "--icon", str(icon),
               "--specpath", str(ROOT / "build"), "--workpath", str(ROOT / "build" / "pyinstaller"),
               "--distpath", str(arguments.output_directory.resolve()),
               "--add-data", f"{ROOT / 'docs'}:docs",
               "--add-data", f"{ROOT / 'examples'}:examples",
               "--add-data", f"{ROOT / 'studio-assets'}:studio-assets",
               '--add-data', f'{runtime}:program-runtime',
               "--add-data", f"{notices}:third-party-notices",
               "--exclude-module", "PySide6.QtWebEngineCore", "--exclude-module", "PySide6.QtWebEngineWidgets",
               "--exclude-module", "PySide6.QtWebEngineQuick", "--exclude-module", "tkinter",
               "--exclude-module", "deltatext_ai", "--exclude-module", "deltatext_studio.ai_panel",
               str(ROOT / "studio_launcher.py")]
    from deltatext.catalog import factory_modules
    for module in factory_modules(): command[-1:-1] = ['--hidden-import', module]
    subprocess.run(command, cwd=ROOT, env=build_environment(), check=True)
    subprocess.run([sys.executable, str(ROOT / "verify_studio_exe.py"),
                    str(arguments.output_directory.resolve() / "DeltaText Studio.exe")], cwd=ROOT, check=True)
    print(f"Built {arguments.output_directory.resolve() / 'DeltaText Studio.exe'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
