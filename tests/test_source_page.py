from threading import Event
from types import SimpleNamespace
import unittest
from unittest.mock import patch, Mock

from launchpad_desktop.launchpad import Cancelled, PAGE_SIZE, list_public_sources
from launchpad_desktop.application import fetch_sources


class SourcePageTests(unittest.TestCase):
    def make_archive(self, count):
        rows = [SimpleNamespace(
            source_package_name=f"package-{i}", source_package_version="1.0-1",
            distro_series_link="https://api.launchpad.net/devel/ubuntu/resolute",
            pocket="Release", status="Published",
        ) for i in range(count)]
        collection = Mock()
        collection.__class__ = list
        archive = Mock(description="Public archive")
        archive.getPublishedSources.return_value = rows
        person = Mock()
        person.getPPAByName.return_value = archive
        session = SimpleNamespace(people={"owner": person})
        return session, person, archive

    def test_paged_sources(self):
        session, person, archive = self.make_archive(PAGE_SIZE + 1)
        with patch("launchpad_desktop.launchpad.public_session", return_value=session):
            first = list_public_sources("owner", "ppa", 0, Event())
            second = list_public_sources("owner", "ppa", PAGE_SIZE, Event())
        person.getPPAByName.assert_called_with(name="ppa")
        archive.getPublishedSources.assert_called_with(status="Published")
        self.assertEqual(len(first.rows), PAGE_SIZE)
        self.assertTrue(first.has_next)
        self.assertEqual(first.rows[0].series, "resolute")
        self.assertEqual(first.rows[0].version, "1.0-1")
        self.assertEqual(first.description, "Public archive")
        self.assertEqual(len(second.rows), 1)
        self.assertFalse(second.has_next)
        self.assertEqual(second.rows[0].name, f"package-{PAGE_SIZE}")

    def test_cancel_before_network(self):
        cancelled = Event()
        cancelled.set()
        with patch("launchpad_desktop.launchpad.public_session") as session:
            with self.assertRaises(Cancelled):
                list_public_sources("owner", "ppa", 0, cancelled)
            session.assert_not_called()

    def test_failure_is_not_empty_success(self):
        publish = Mock()
        def fail(*args):
            raise TimeoutError("do not expose response details")
        fetch_sources("owner", "ppa", 0, Event(), publish, reader=fail)
        publish.assert_called_once_with("source_error", "Paketabfrage fehlgeschlagen: TimeoutError")


if __name__ == "__main__":
    unittest.main()
