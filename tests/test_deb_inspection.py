"""Local Debian package inspection with synthetic real ar/tar containers."""
import gzip
import io
import lzma
from pathlib import Path
import tarfile
from tempfile import TemporaryDirectory
from threading import Event
from unittest import TestCase

from launchpad_desktop.deb_inspection import DebInspectionError, inspect_deb, inspect_deb_bytes
from launchpad_desktop.launchpad import Cancelled


def tar(entries):
    data = io.BytesIO()
    with tarfile.open(fileobj=data, mode="w") as archive:
        for name, content in entries:
            item = tarfile.TarInfo(name)
            item.size = len(content)
            archive.addfile(item, io.BytesIO(content))
    return data.getvalue()


def ar(entries):
    result = bytearray(b"!<arch>\n")
    for name, body in entries:
        header = f"{name+'/':16}{0:<12}{0:<6}{0:<6}{'100644':<8}{len(body):<10}\x60\n".encode("ascii")
        assert len(header) == 60
        result.extend(header + body)
        if len(body) % 2:
            result.extend(b"\n")
    return bytes(result)


CONTROL = b"Package: demo\nVersion: 1.2-3\nArchitecture: amd64\nDepends: libc6 (>= 2.34)\n"


class DebInspectionTests(TestCase):
    def test_reads_real_archive_members_without_extracting(self):
        with TemporaryDirectory() as directory:
            root = Path(directory)
            path = root / "demo.deb"
            path.write_bytes(ar((("debian-binary", b"2.0\n"),
                ("control.tar.gz", gzip.compress(tar((("./control", CONTROL), ("./postinst", b"not executed"))))),
                ("data.tar.xz", lzma.compress(tar((("./usr/bin/demo", b"abc"), ("../outside", b"no extraction"))))))))
            result = inspect_deb(path, Event())
            self.assertEqual(result.control, CONTROL.decode())
            self.assertEqual(result.filename, "demo.deb")
            self.assertTrue(result.complete)
            self.assertEqual([m.name for m in result.control_members], ["./control", "./postinst"])
            self.assertEqual([(m.name, m.size) for m in result.data_members],
                             [("./usr/bin/demo", 3), ("../outside", 13)])
            self.assertEqual(list(root.iterdir()), [path])
            self.assertEqual(inspect_deb_bytes(path.read_bytes(), path.name, Event()), result)

    def test_rejects_bad_or_missing_control_and_cancellation(self):
        with TemporaryDirectory() as directory:
            path = Path(directory) / "broken.deb"
            path.write_bytes(b"not an ar archive")
            with self.assertRaises(DebInspectionError):
                inspect_deb(path, Event())
            path.write_bytes(ar((("debian-binary", b"2.0\n"),
                ("control.tar", tar((("postinst", b"script"),))),
                ("data.tar", tar(())))))
            with self.assertRaises(DebInspectionError):
                inspect_deb(path, Event())
            cancelled = Event()
            cancelled.set()
            with self.assertRaises(Cancelled):
                inspect_deb(path, cancelled)

    def test_zstandard_when_runtime_supports_it(self):
        try:
            from compression import zstd
        except ImportError:
            self.skipTest("stdlib Zstandard requires Python 3.14")
        with TemporaryDirectory() as directory:
            path = Path(directory) / "demo.deb"
            path.write_bytes(ar((("debian-binary", b"2.0\n"),
                ("control.tar.zst", zstd.compress(tar((("control", CONTROL),)))),
                ("data.tar.zst", zstd.compress(tar((("usr/share/demo", b"data"),)))))))
            self.assertEqual(inspect_deb(path, Event()).data_members[0].name, "usr/share/demo")
