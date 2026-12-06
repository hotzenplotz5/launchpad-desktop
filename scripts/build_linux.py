"""Build a private Ubuntu 24.04 amd64 test .deb from the existing Qt app."""
import importlib.metadata
import json
from pathlib import Path
import platform
import shutil
import struct
import subprocess
import sys
import tempfile

if __package__:
    from .build_windows import app_version, digest, file_hashes, git_text, release_notes
    from .compile_translations import compile_catalog
else:
    from build_windows import app_version, digest, file_hashes, git_text, release_notes
    from compile_translations import compile_catalog


ROOT = Path(__file__).resolve().parents[1]
NAME = "LaunchpadDesktop"
PACKAGE = "launchpad-desktop"
DEPENDENCIES = (
    "libc6 (>= 2.39)", "libglib2.0-0t64", "libgl1", "libegl1",
    "libxkbcommon0", "libxkbcommon-x11-0", "libxcb-cursor0",
    "libxcb-icccm4", "libxcb-image0", "libxcb-keysyms1",
    "libxcb-render-util0", "libxcb-randr0", "libxcb-shape0",
    "libxcb-xfixes0", "libxcb-xinerama0", "libxcb-xkb1",
    "libx11-xcb1", "libdbus-1-3", "libfontconfig1", "libfreetype6",
)


def require_linux(system, machine, pointer_size, distro):
    if (system != "linux" or machine.lower() not in ("x86_64", "amd64")
            or pointer_size != 8 or distro.get("ID") != "ubuntu"
            or distro.get("VERSION_ID") != "24.04"):
        raise RuntimeError("Build on Ubuntu 24.04 with amd64 Python")


def bundle_command(python, root, output):
    return [str(python), "-m", "PyInstaller", "--noconfirm", "--onedir", "--noupx",
            "--name", NAME, "--paths", str(root / "src"),
            "--add-data", str(root / "src/launchpad_desktop/assets/app.svg") + ":launchpad_desktop/assets",
            "--add-data", str(output / "launchpad_en.qm") + ":launchpad_desktop/translations",
            "--distpath", str(output / "dist"), "--workpath", str(output / "work"),
            "--specpath", str(output), "--hidden-import", "keyring.backends.SecretService",
            "--collect-data", "launchpadlib", "--collect-data", "lazr.restfulclient",
            "--collect-data", "certifi", "--copy-metadata", "launchpadlib",
            "--copy-metadata", "keyring", str(root / "scripts/windows_entry.py")]


def package_control(version):
    return "\n".join((
        "Package: " + PACKAGE,
        "Version: " + version,
        "Architecture: amd64",
        "Section: devel",
        "Priority: optional",
        "Maintainer: Launchpad Desktop contributors <hotzenplotz5@gmx.de>",
        "Depends: " + ", ".join(DEPENDENCIES),
        "Recommends: gnome-keyring, xdg-utils",
        "Description: Native Launchpad package and build manager",
        " Manage PPAs, recipes, builds and GitHub repositories with Qt.",
        "",
    ))


def stage_package(root, output, version):
    stage = output / "package"
    bundle = output / "dist" / NAME
    if not (bundle / NAME).is_file():
        raise RuntimeError("Expected Linux executable was not produced")
    target = stage / "opt" / PACKAGE
    target.parent.mkdir(parents=True)
    shutil.copytree(bundle, target, symlinks=True)
    control = stage / "DEBIAN"
    control.mkdir()
    (control / "control").write_text(package_control(version), encoding="utf-8")
    launcher = stage / "usr/bin" / PACKAGE
    launcher.parent.mkdir(parents=True)
    launcher.write_text('#!/bin/sh\nexec /opt/launchpad-desktop/LaunchpadDesktop "$@"\n', encoding="utf-8")
    launcher.chmod(0o755)
    desktop = stage / "usr/share/applications" / (PACKAGE + ".desktop")
    desktop.parent.mkdir(parents=True)
    desktop.write_text("[Desktop Entry]\nType=Application\nName=Launchpad Desktop\n"
                       "Exec=launchpad-desktop\nIcon=launchpad-desktop\nTerminal=false\n"
                       "Categories=Development;\n", encoding="utf-8")
    icon = stage / "usr/share/icons/hicolor/scalable/apps" / (PACKAGE + ".svg")
    icon.parent.mkdir(parents=True)
    shutil.copyfile(root / "src/launchpad_desktop/assets/app.svg", icon)
    documentation = stage / "usr/share/doc" / PACKAGE
    documentation.mkdir(parents=True)
    shutil.copyfile(root / "LICENSE", documentation / "copyright")
    return stage


def main():
    require_linux(sys.platform, platform.machine(), struct.calcsize("P"), platform.freedesktop_os_release())
    version = app_version((ROOT / "src/launchpad_desktop/__init__.py").read_text(encoding="utf-8"))
    head = git_text("rev-parse", "HEAD")
    dirty = bool(git_text("status", "--porcelain", "--untracked-files=normal"))
    base = ROOT / ".build/linux"
    base.mkdir(parents=True, exist_ok=True)
    output = Path(tempfile.mkdtemp(prefix=f"{version}-{head[:12]}-", dir=base))
    print(f"BUILD_DIR={output}", flush=True)
    compile_catalog(output / "launchpad_en.qm")
    subprocess.run(bundle_command(sys.executable, ROOT, output), cwd=ROOT, check=True)
    stage = stage_package(ROOT, output, version)
    package = output / f"{PACKAGE}_{version}_amd64.deb"
    subprocess.run(["dpkg-deb", "--root-owner-group", "--build", str(stage), str(package)], check=True)
    manifest = {"app_version": version, "git_head": head, "source_dirty_at_start": dirty,
                "python": platform.python_version(), "platform": "linux-ubuntu24.04-amd64",
                "release_notes": release_notes((ROOT / "CHANGELOG.md").read_text(encoding="utf-8"), version),
                "packages": dict(sorted((d.metadata["Name"], d.version) for d in importlib.metadata.distributions()
                                        if d.metadata["Name"])),
                "bundle_files_sha256": file_hashes(output / "dist" / NAME),
                "package": {"file": package.name, "sha256": digest(package)}}
    (output / "build-manifest.json").write_text(json.dumps(manifest, indent=2, sort_keys=True) + "\n",
                                                encoding="utf-8")
    print(f"PACKAGE={package}", flush=True)
    print(f"MANIFEST={output / 'build-manifest.json'}", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
