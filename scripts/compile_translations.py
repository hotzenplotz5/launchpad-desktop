"""Compile the existing Qt TS catalog for source runs or packaging."""
import argparse
from pathlib import Path
import shutil
import subprocess
import sys


ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "src/launchpad_desktop/translations/launchpad_en.ts"


def compile_catalog(destination):
    destination = Path(destination)
    destination.parent.mkdir(parents=True, exist_ok=True)
    suffix = ".exe" if sys.platform == "win32" else ""
    sibling = Path(sys.executable).parent / ("pyside6-lrelease" + suffix)
    compiler = str(sibling) if sibling.is_file() else shutil.which("pyside6-lrelease")
    if not compiler:
        raise RuntimeError("pyside6-lrelease not found; install requirements.txt")
    subprocess.run([compiler, str(SOURCE), "-qm", str(destination)], check=True)
    if not destination.is_file():
        raise RuntimeError("Qt translation catalog was not generated")
    return destination


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=SOURCE.with_suffix(".qm"))
    print(compile_catalog(parser.parse_args().output))
