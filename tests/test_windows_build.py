from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from scripts.build_windows import app_version, bundle_command, digest, file_hashes, installer_command, require_windows, release_notes


class WindowsBuildTests(TestCase):
    def test_version_read_without_executing_source(self):
        self.assertEqual(app_version('__version__ = "0.1.29"\nraise Exception()'), "0.1.29")
        for source in ('__version__ = "x"', '__version__ = "1.2.3-beta"', 'pass'):
            with self.assertRaises(ValueError):
                app_version(source)

    def test_windows_x64_required(self):
        require_windows("win32", "AMD64", 8)
        for system, machine, size in (("linux", "x86_64", 8), ("win32", "AMD64", 4), ("win32", "ARM64", 8)):
            with self.assertRaises(RuntimeError):
                require_windows(system, machine, size)

    def test_bundle_uses_explicit_paths_and_no_uac(self):
        root, output = Path("a folder/repo"), Path("another folder/output")
        args = bundle_command(Path("build env/python.exe"), root, output)
        self.assertEqual(args[:3], [str(Path("build env/python.exe")), "-m", "PyInstaller"])
        self.assertIn("--onedir", args)
        self.assertIn("--windowed", args)
        self.assertNotIn("--uac-admin", args)
        self.assertIn("keyring.backends.Windows", args)
        self.assertEqual(args[-1], str(root / "scripts/windows_entry.py"))
        self.assertIn(str(output / "dist"), args)
        self.assertIn(str(output / "launchpad_en.qm") + ":launchpad_desktop/translations", args)
        self.assertEqual(args[args.index("--icon") + 1], str(output / "app.ico"))
        self.assertEqual(args[args.index("--add-data") + 1], str(root / "src/launchpad_desktop/assets/app.svg") + ":launchpad_desktop/assets")

    def test_installer_defines_version_and_bundle(self):
        output = Path("a folder/output")
        args = installer_command(Path("Inno Setup/ISCC.exe"), Path("repo"), output, "0.1.29")
        self.assertIn("/DAppVersion=0.1.29", args)
        self.assertIn("/DBundleDir=" + str(output / "dist/LaunchpadDesktop"), args)
        self.assertIn("/O" + str(output), args)
        self.assertIn("/DAppIcon=" + str(output / "app.ico"), args)

    def test_display_name_changes_without_installer_identity_change(self):
        source = (Path(__file__).resolve().parents[1] / "scripts/windows_installer.iss").read_text(encoding="utf-8")
        self.assertIn("AppName=Launchpad App\n", source)
        self.assertIn("AppId=LaunchpadDesktop\n", source)
        self.assertIn("DefaultDirName={localappdata}\\Programs\\LaunchpadDesktop\n", source)
        self.assertIn("OutputBaseFilename=LaunchpadDesktop-", source)
        self.assertIn('Name: "{autoprograms}\\Launchpad App";', source)

    def test_manifest_hashes_all_nested_files(self):
        with TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "nested").mkdir()
            (root / "nested" / "data").write_bytes(b"abc")
            (root / "app.exe").write_bytes(b"xyz")
            hashes = file_hashes(root)
            self.assertEqual(hashes["nested/data"], "ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad")
            self.assertEqual(hashes["app.exe"], digest(root / "app.exe"))
            self.assertEqual(len(hashes), 2)

    def test_exact_release_notes(self):
        source = "# Änderungen\n\n## 0.1.34\n\nNeu\n\n## 0.1.33\n\nAlt\n"
        self.assertEqual(release_notes(source, "0.1.34"), "Neu")
        self.assertEqual(release_notes(source, "0.1.33"), "Alt")
        self.assertEqual(release_notes(source, "0.1.3"), "")
