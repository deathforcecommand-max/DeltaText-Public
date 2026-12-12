"""GUI and desktop integration tests; run with the Studio virtual environment."""

import importlib.util
import unittest
from pathlib import Path


def load_tests(loader, tests, pattern):
    if importlib.util.find_spec("PySide6") is None:
        class DesktopDependenciesMissing(unittest.TestCase):
            @unittest.skip("Studio tests need the private environment from studio-requirements.txt; core tests need no GUI dependencies.")
            def test_studio_dependencies(self):
                pass
        return loader.loadTestsFromTestCase(DesktopDependenciesMissing)
    return loader.discover(str(Path(__file__).parent), pattern or "test*.py", str(Path(__file__).resolve().parents[1]))
