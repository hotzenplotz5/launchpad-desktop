from contextlib import contextmanager
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Event
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

from launchpad_desktop.cache import Cache
from launchpad_desktop.launchpad import Archive, RecipeChanged, SourcePublication, WriteUnconfirmed
from launchpad_desktop.operations import (
    CopyRequest, CopyResult, check_copy, compare_publications, copy_package,
    list_binary_publications, remove_publication,
)

REQ = CopyRequest("stable", "daily", "plugin", "1", "noble", "noble", "Release", True)
BIN = ("plugin", "1", "amd64")
ROOT = "https://api.launchpad.net/devel/~test/+archive/ubuntu/stable"


def binary(status):
    return SimpleNamespace(binary_package_name="plugin", binary_package_version="1",
                           distro_arch_series_link="https://api.launchpad.net/devel/ubuntu/noble/amd64",
                           pocket="Release", status=status)


def client(source=(), target=()):
    lp = Mock()
    lp.me.name = "test"
    a, b = Mock(self_link=ROOT), Mock()
    a.getPublishedSources.return_value = source
    b.getPublishedSources.return_value = target
    person = Mock()
    person.getPPAByName.side_effect = lambda name: {"stable": a, "daily": b}[name]
    lp.people = {"test": person}
    lp.distributions = {"ubuntu": Mock()}
    return lp, a, b


def publication(status):
    record = Mock()
    record.getPublishedBinaries.return_value = [binary(status)]
    return record


def factory(*clients):
    clients = iter(clients)

    @contextmanager
    def open_session(account):
        yield next(clients)
    return open_session


class TrackingTests(unittest.TestCase):
    def test_persistence_restart_and_account_isolation(self):
        with TemporaryDirectory() as directory:
            path = Path(directory) / "cache.sqlite3"
            cache = Cache(path)
            cache.save("test", (Archive("stable", "Stable"),))
            first = CopyResult(REQ, "unconfirmed", (BIN,), (BIN,))
            cache.save_copy("test", first)
            later = CopyResult(REQ, "source_published", (BIN,), (BIN,),
                               ((*BIN, "Pending"),), "2026-12-05T12:00:00+00:00")
            Cache(path).save_copy("test", later)
            self.assertEqual(Cache(path).load_copies("test"), (later,))
            self.assertEqual(Cache(path).load_copies("other"), ())
            self.assertEqual(Cache(path).load("test").archives, (Archive("stable", "Stable"),))

    def test_pending_binary_is_visible_but_not_confirmed(self):
        lp, _, target = client(target=[publication("Pending")])
        result = check_copy("test", CopyResult(REQ, "accepted", (BIN,), (BIN,)),
                            Event(), factory(lp))
        self.assertEqual(result.state, "source_published")
        self.assertEqual(result.observed_binaries, ((*BIN, "Pending"),))
        self.assertEqual(result.missing_binaries, (BIN,))
        self.assertTrue(result.checked_at)
        target.copyPackage.assert_not_called()

    def test_historical_comparison_is_read_only(self):
        lp, _, target = client([publication("Published")], [publication("Published")])
        with patch("launchpad_desktop.operations.public_session", return_value=lp):
            result = compare_publications("test", REQ, Event())
        self.assertEqual(result.state, "published")
        target.copyPackage.assert_not_called()

    def test_persist_intent_before_post(self):
        lp, _, target = client([publication("Published")], [])
        later, _, _ = client(target=[])
        saved = []
        target.copyPackage.side_effect = lambda **kwargs: self.assertEqual(saved[0].state, "unconfirmed")
        result = copy_package("test", REQ, Event(), factory(lp, later), saved.append)
        self.assertEqual(result.state, "accepted")
        self.assertEqual(saved[0].expected_binaries, (BIN,))
        target.copyPackage.assert_called_once()

    def test_binary_view_uses_exact_filter_and_architecture(self):
        lp, _, target = client()
        target.getPublishedBinaries.return_value = [binary("Published")]
        with patch("launchpad_desktop.operations.public_session", return_value=lp):
            page = list_binary_publications("test", "daily", 0, Event(), "plugin")
        target.getPublishedBinaries.assert_called_once_with(status="Published", binary_name="plugin", exact_match=True)
        self.assertEqual(page.rows[0].cells, ("plugin", "1", "noble", "amd64", "Release", "Published"))

    def test_binary_view_can_select_pending_publications(self):
        lp, _, target = client()
        target.getPublishedBinaries.return_value = [binary("Pending")]
        with patch("launchpad_desktop.operations.public_session", return_value=lp):
            page = list_binary_publications("test", "daily", 0, Event(), "plugin", "Pending")
        target.getPublishedBinaries.assert_called_once_with(status="Pending", binary_name="plugin", exact_match=True)
        self.assertEqual(page.rows[0].cells[-1], "Pending")

    def test_removal_checks_exact_archive_and_fresh_status(self):
        lp, _, _ = client()
        later, _, _ = client()
        selected = SourcePublication("plugin", "1", "noble", "Release", "Published", ROOT + "/+sourcepub/1")
        record = Mock(archive_link=ROOT, source_package_name="plugin", source_package_version="1",
                      distro_series_link="https://api.launchpad.net/devel/ubuntu/noble",
                      pocket="Release", status="Published", scheduled_deletion_date=None, date_made_pending=None)
        lp.load.return_value = record
        later.load.return_value = SimpleNamespace(status="Deleted")
        self.assertEqual(remove_publication("test", ("stable", selected, "test"), Event(),
                                            factory(lp, later)), "Deleted")
        record.requestDeletion.assert_called_once_with(removal_comment="test")
        later.load.assert_called_once_with(selected.link)

    def test_wrong_archive_never_removed(self):
        lp, _, _ = client()
        selected = SourcePublication("plugin", "1", "noble", "Release", "Published", ROOT + "/+sourcepub/1")
        record = Mock(archive_link=ROOT + "-other")
        lp.load.return_value = record
        with self.assertRaises(RecipeChanged):
            remove_publication("test", ("stable", selected, ""), Event(), factory(lp))
        record.requestDeletion.assert_not_called()


if __name__ == "__main__":
    unittest.main()
