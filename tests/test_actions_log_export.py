from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Event
from unittest import TestCase
from unittest.mock import patch, MagicMock

from launchpad_desktop.github_actions import export_job_log
from launchpad_desktop.launchpad import Cancelled, LOG_PREVIEW_BYTES


class ActionsLogExportTests(TestCase):
    def setUp(self):
        self.cancel = Event()
        self.temp = TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.path = Path(self.temp.name) / "job.log"
        self.path.write_bytes(b"old")
        self.target = (None, "owner/repo", 9)
        self.response = MagicMock()
        self.response.__enter__.return_value = self.response
        self.response.geturl.return_value = "https://logs.example.test/file"
        self.response.headers.get_content_type.return_value = "text/plain"
        p = patch("launchpad_desktop.github_actions.urlopen", return_value=self.response)
        self.open = p.start()
        self.addCleanup(p.stop)

    def assert_no_temporary(self):
        self.assertEqual(list(self.path.parent.iterdir()), [self.path])

    def test_complete_export_exceeds_preview(self):
        block = b"x" * (64 * 1024)
        count = LOG_PREVIEW_BYTES // len(block) + 1
        self.response.read.side_effect = [block] * count + [b"\xff\n", b""]
        name, size = export_job_log(self.target, self.path, self.cancel)
        self.assertEqual(name, str(self.path))
        self.assertEqual(size, count * len(block) + 2)
        self.assertEqual(self.path.read_bytes(), block * count + b"\xff\n")
        self.assert_no_temporary()

    def test_interrupted_download_preserves_destination(self):
        self.response.read.side_effect = [b"partial", TimeoutError()]
        with self.assertRaises(TimeoutError):
            export_job_log(self.target, self.path, self.cancel)
        self.assertEqual(self.path.read_bytes(), b"old")
        self.assert_no_temporary()

    def test_cancelled_download_preserves_destination(self):
        def read(_):
            self.cancel.set()
            return b"partial"
        self.response.read.side_effect = read
        with self.assertRaises(Cancelled):
            export_job_log(self.target, self.path, self.cancel)
        self.assertEqual(self.path.read_bytes(), b"old")
        self.assert_no_temporary()

    def test_bad_response_no_overwrite(self):
        self.response.headers.get_content_type.return_value = "text/html"
        with self.assertRaises(ValueError):
            export_job_log(self.target, self.path, self.cancel)
        self.assertEqual(self.path.read_bytes(), b"old")
        self.assert_no_temporary()

    def test_short_content_length_preserves_destination(self):
        self.response.headers.get.return_value = "100"
        self.response.read.side_effect = [b"partial", b""]
        with self.assertRaises(OSError):
            export_job_log(self.target, self.path, self.cancel)
        self.assertEqual(self.path.read_bytes(), b"old")
        self.assert_no_temporary()
