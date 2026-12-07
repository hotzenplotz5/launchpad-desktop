"""Linux package layout and command contract, independent of host OS."""
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from scripts.build_linux import bundle_command, package_control, require_linux, stage_package


class LinuxBuildTests(TestCase):
    def test_build_baseline(self):
        ubuntu = {"ID": "ubuntu", "VERSION_ID": "24.04"}
        require_linux("linux", "x86_64", 8, ubuntu)
        for platform, machine, size, distro in (
            ("win32", "AMD64", 8, ubuntu),
            ("linux", "arm64", 8, ubuntu),
            ("linux", "x86_64", 4, ubuntu),
            ("linux", "x86_64", 8, {"ID": "ubuntu", "VERSION_ID": "22.04"}),
        ):
            with self.assertRaises(RuntimeError):
                require_linux(platform, machine, size, distro)

    def test_native_bundle_uses_existing_entry_and_secret_service(self):
        root, output = Path("repo path"), Path("output path")
        args = bundle_command("python", root, output)
        self.assertIn("keyring.backends.SecretService", args)
        self.assertNotIn("keyring.backends.Windows", args)
        self.assertIn(str(output / "launchpad_en.qm") + ":launchpad_desktop/translations", args)
        self.assertEqual(args[-1], str(root / "scripts/windows_entry.py"))

    def test_deb_stage_has_desktop_entry_no_maintainer_scripts(self):
        with TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "src/launchpad_desktop/assets").mkdir(parents=True)
            (root / "src/launchpad_desktop/assets/app.svg").write_text("<svg/>", encoding="utf-8")
            (root / "LICENSE").write_text("test", encoding="utf-8")
            output = root / "out"
            bundle = output / "dist/LaunchpadDesktop"
            bundle.mkdir(parents=True)
            (bundle / "LaunchpadDesktop").write_bytes(b"fixture")
            stage = stage_package(root, output, "0.1.48")
            self.assertTrue((stage / "opt/launchpad-desktop/LaunchpadDesktop").is_file())
            self.assertIn('exec /opt/launchpad-desktop/LaunchpadDesktop "$@"',
                          (stage / "usr/bin/launchpad-desktop").read_text())
            desktop = (stage / "usr/share/applications/launchpad-desktop.desktop").read_text()
            self.assertIn("Name=Launchpad App\n", desktop)
            self.assertIn("Exec=launchpad-desktop", desktop)
            self.assertIn("Package: launchpad-desktop\n", package_control("0.1.48"))
            self.assertTrue((stage / "usr/share/icons/hicolor/scalable/apps/launchpad-desktop.svg").is_file())
            self.assertEqual([p.name for p in (stage / "DEBIAN").iterdir()], ["control"])
            self.assertIn("Architecture: amd64", package_control("0.1.48"))
            self.assertIn("libxcb-cursor0", package_control("0.1.48"))
