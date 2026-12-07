"""Run shared refresh contracts in the existing mobile host suite."""
import importlib.util
from pathlib import Path

_spec = importlib.util.spec_from_file_location("shared_package_refresh_tests",
    Path(__file__).resolve().parents[2] / "tests" / "test_package_refresh.py")
_module = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_module)

def load_tests(loader, tests, pattern):
    return loader.loadTestsFromModule(_module)
