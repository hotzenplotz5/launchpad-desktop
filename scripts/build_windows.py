"""Build a local Windows x64 bundle, optionally compile an Inno Setup installer."""
import argparse
import hashlib
import importlib.metadata
import json
from pathlib import Path
import platform
import re
import shutil
import struct
import subprocess
import sys
import tempfile


ROOT = Path(__file__).resolve().parents[1]
NAME = "LaunchpadDesktop"


def app_version(source):
    match = re.search(r'^__version__ = "([0-9]+\.[0-9]+\.[0-9]+)"$', source, re.MULTILINE)
    if not match:
        raise ValueError("Missing numeric application version")
    return match.group(1)


def release_notes(source, version):
    """Select only the exact version's section, never another build's notes."""
    heading = "## " + version
    lines = source.splitlines()
    for i, line in enumerate(lines):
        if line.strip() == heading:
            result = []
            for item in lines[i + 1:]:
                if item.startswith("## "):
                    break
                result.append(item)
            return "\n".join(result).strip()[:12000]
    return ""


def require_windows(system, machine, pointer_size):
    if system != "win32" or machine.lower() not in ("amd64", "x86_64") or pointer_size != 8:
        raise RuntimeError("Run the build on Windows with x64 Python")


def bundle_command(python, root, output):
    return [str(python), "-m", "PyInstaller", "--noconfirm", "--onedir", "--windowed", "--noupx",
            "--name", NAME, "--paths", str(root / "src"),
            "--icon", str(output / "app.ico"),
            "--add-data", str(root / "src/launchpad_desktop/assets/app.svg") + ":launchpad_desktop/assets",
            "--add-data", str(output / "launchpad_en.qm") + ":launchpad_desktop/translations",
            "--distpath", str(output / "dist"), "--workpath", str(output / "work"),
            "--specpath", str(output), "--hidden-import", "keyring.backends.Windows",
            "--collect-data", "launchpadlib", "--collect-data", "lazr.restfulclient",
            "--collect-data", "certifi", "--copy-metadata", "launchpadlib",
            "--copy-metadata", "keyring", str(root / "scripts" / "windows_entry.py")]


def installer_command(compiler, root, output, version):
    return [str(compiler), "/DAppVersion=" + version,
            "/DBundleDir=" + str(output / "dist" / NAME),
            "/DAppIcon=" + str(output / "app.ico"),
            "/O" + str(output), str(root / "scripts" / "windows_installer.iss")]


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def file_hashes(directory):
    return {path.relative_to(directory).as_posix(): digest(path)
            for path in sorted(directory.rglob("*")) if path.is_file()}


def git_text(*args):
    return subprocess.check_output(["git", *args], cwd=ROOT, text=True).strip()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--iscc", type=Path, help="Optional path to the installed Inno Setup ISCC.exe")
    args = parser.parse_args()
    require_windows(sys.platform, platform.machine(), struct.calcsize("P"))
    compiler = args.iscc.resolve() if args.iscc is not None else None
    if compiler is not None and not compiler.is_file():
        parser.error("The specified ISCC.exe was not found")
    version = app_version((ROOT / "src/launchpad_desktop/__init__.py").read_text(encoding="utf-8"))
    head = git_text("rev-parse", "HEAD")
    dirty = bool(git_text("status", "--porcelain", "--untracked-files=normal"))
    base = ROOT / ".build" / "windows"
    base.mkdir(parents=True, exist_ok=True)
    output = Path(tempfile.mkdtemp(prefix=f"{version}-{head[:12]}-", dir=base))
    print(f"BUILD_DIR={output}", flush=True)
    sys.path.insert(0, str(ROOT / "src"))
    from launchpad_desktop.app_brand import write_windows_icon
    write_windows_icon(output / "app.ico")
    from compile_translations import compile_catalog
    compile_catalog(output / "launchpad_en.qm")
    subprocess.run(bundle_command(sys.executable, ROOT, output), cwd=ROOT, check=True)
    bundle = output / "dist" / NAME
    if not (bundle / (NAME + ".exe")).is_file():
        raise RuntimeError("Expected Windows executable was not produced")
    shutil.copyfile(ROOT / "LICENSE", bundle / "LICENSE.txt")
    manifest = {"app_version": version, "git_head": head, "source_dirty_at_start": dirty,
                "python": platform.python_version(), "platform": "windows-x64",
                "release_notes": release_notes((ROOT / "CHANGELOG.md").read_text(encoding="utf-8"), version),
                "packages": dict(sorted((d.metadata["Name"], d.version) for d in importlib.metadata.distributions()
                                        if d.metadata["Name"])),
                "bundle_files_sha256": file_hashes(bundle)}
    if compiler is not None:
        subprocess.run(installer_command(compiler, ROOT, output, version), cwd=ROOT, check=True)
        installer = output / f"{NAME}-{version}-win-x64-setup.exe"
        manifest["installer"] = {"file": installer.name, "sha256": digest(installer),
                                 "compiler_sha256": digest(compiler)}
        print(f"INSTALLER={installer}", flush=True)
    (output / "build-manifest.json").write_text(json.dumps(manifest, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(f"EXE={bundle / (NAME + '.exe')}", flush=True)
    print(f"MANIFEST={output / 'build-manifest.json'}", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
