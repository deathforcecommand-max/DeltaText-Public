"""Verify the packaged app and its worker without access to a Python install."""

import argparse
import json
import os
import shutil
import subprocess
import tempfile
from pathlib import Path


ROOT = Path(__file__).resolve().parent


def verify(executable, report=None):
    report = Path(report or ROOT / "build" / "windows-smoke.json").resolve()
    report.parent.mkdir(parents=True, exist_ok=True)
    report.unlink(missing_ok=True)
    with tempfile.TemporaryDirectory(prefix="deltatext-standalone-") as directory:
        isolated = Path(directory) / "DeltaText Studio.exe"
        shutil.copy2(executable, isolated)
        ignored = {"PYTHONPATH", "PYTHONHOME", "VIRTUAL_ENV", "QT_PLUGIN_PATH", "QT_QPA_PLATFORM_PLUGIN_PATH"}
        environment = {key: value for key, value in os.environ.items() if key.upper() not in ignored}
        environment["PATH"] = str(Path(os.environ.get("SystemRoot", "C:/Windows")) / "System32")
        environment["QT_QPA_PLATFORM"] = "offscreen"
        result = subprocess.run([str(isolated), "--smoke-test", str(report)], cwd=directory,
                                env=environment, capture_output=True, timeout=150)
    if result.returncode != 0:
        details = result.stderr.decode("utf-8", errors="replace")
        if report.exists():
            details += report.read_text(encoding="utf-8")
        raise RuntimeError(f"Standalone smoke test failed ({result.returncode}).\n{details}")
    data = json.loads(report.read_text(encoding="utf-8"))
    expected = {'clipboard', 'library hub', 'public edition', 'bundled documentation', 'editor intelligence', 'interpreter', 'input',
                'MAKE creation','MAKE debugger','condition choices','OPEN validation',
                'explorer filters',
                'extra clause diagnostics',
                'optional terminators',
                'input expression','expanded language','scopes history THEN CHECK','source modules','game2d','stop game',
                'shared Graphics','GUI controls','Animation timeline','Academy guarded worker','bundled Audio example',
                'files', 'debugger', 'error', 'comparison diagnostics', 'build executable', 'stop', 'preview'}
    checks = data.get('checks', [])
    if (not data.get("success") or len(checks) != len(expected)
            or {item.get('name') for item in checks} != expected
            or not all(item.get('passed') for item in checks)):
        raise RuntimeError(f"Standalone checks failed: {data}")
    print(f"Standalone executable passed all {len(expected)} checks, including structured comparison diagnostics.")
    return data


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("executable", type=Path)
    arguments = parser.parse_args()
    verify(arguments.executable.resolve())


if __name__ == "__main__":
    main()
