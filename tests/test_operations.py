from contextlib import contextmanager
from threading import Event
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

from launchpad_desktop.launchpad import RecipeChanged, WriteUnconfirmed
from launchpad_desktop.operations import (
    CopyRequest, CopyResult, check_copy, copy_package, read_choices,
    request_recipe_build, save_recipe_text, list_binary_publications,
)

LINK = "https://api.launchpad.net/devel/~test/+recipe/plugin"
REQUEST = CopyRequest("stable", "daily", "plugin", "1.0", "noble", "noble", "Release", True)
BINARY = ("plugin", "1.0", "amd64")


def factory_for(*clients):
    clients = iter(clients)

    @contextmanager
    def factory(account):
        yield next(clients)

    return factory


def publication(*names):
    record = Mock()
    record.getPublishedBinaries.return_value = [
        SimpleNamespace(binary_package_name=name, binary_package_version="1.0",
                        distro_arch_series_link="https://api.launchpad.net/devel/ubuntu/noble/amd64",
                        status="Published")
        for name in names
    ]
    return record


def client(source_records, target_records):
    source, target = Mock(), Mock()
    source.getPublishedSources.return_value = source_records
    target.getPublishedSources.return_value = target_records
    person = Mock()
    person.getPPAByName.side_effect = lambda name: {"stable": source, "daily": target}[name]
    series = SimpleNamespace(name="noble")
    distribution = Mock()
    distribution.getSeries.return_value = series
    lp = Mock()
    lp.me.name = "test"
    lp.people = {"test": person}
    lp.distributions = {"ubuntu": distribution}
    return lp, source, target, series


class CopyTests(unittest.TestCase):
    def test_submit_once_and_distinguish_publication(self):
        first, source, target, series = client([publication("plugin", "player")], [])
        later, _, _, _ = client([], [])
        result = copy_package("test", REQUEST, Event(), factory_for(first, later))
        source.getPublishedSources.assert_called_once_with(
            source_name="plugin", version="1.0", exact_match=True,
            distro_series=series, pocket="Release", status="Published")
        target.copyPackage.assert_called_once_with(
            from_archive=source, source_name="plugin", version="1.0",
            from_series="noble", from_pocket="Release", to_series="noble",
            to_pocket="Release", include_binaries=True, move=False)
        self.assertEqual(result.state, "accepted")
        self.assertEqual(len(result.missing_binaries), 2)

    def test_partial_binaries_are_not_complete(self):
        first, _, _, _ = client([], [publication("plugin")])
        expected = (BINARY, ("player", "1.0", "amd64"))
        result = check_copy("test", CopyResult(REQUEST, "accepted", expected),
                            Event(), factory_for(first))
        self.assertEqual(result.state, "source_published")
        self.assertEqual(result.missing_binaries, (expected[1],))

    def test_published_with_all_observed_binaries(self):
        first, _, _, _ = client([], [publication("plugin")])
        result = check_copy("test", CopyResult(REQUEST, "accepted", (BINARY,)),
                            Event(), factory_for(first))
        self.assertEqual(result.state, "published")

    def test_timeout_does_not_repeat_copy(self):
        first, _, target, _ = client([publication("plugin")], [])
        target.copyPackage.side_effect = TimeoutError()
        later, _, _, _ = client([], [])
        result = copy_package("test", REQUEST, Event(), factory_for(first, later))
        target.copyPackage.assert_called_once()
        self.assertEqual(result.state, "unconfirmed")

    def test_disappeared_publication_is_no_longer_published(self):
        first, _, _, _ = client([], [])
        result = check_copy("test", CopyResult(REQUEST, "published", (BINARY,)),
                            Event(), factory_for(first))
        self.assertEqual(result.state, "not_published")

    def test_existing_source_is_not_copied_again(self):
        first, _, target, _ = client([publication("plugin")], [publication("plugin")])
        result = copy_package("test", REQUEST, Event(), factory_for(first))
        self.assertEqual(result.state, "published")
        target.copyPackage.assert_not_called()

    def test_missing_source_does_not_submit(self):
        first, _, target, _ = client([], [])
        with self.assertRaises(RecipeChanged):
            copy_package("test", REQUEST, Event(), factory_for(first))
        target.copyPackage.assert_not_called()


class BinaryPublicationTests(unittest.TestCase):
    def test_observed_build_reference_preserves_filters_and_pagination(self):
        lp, _, archive, _ = client([], [])
        fields = dict(binary_package_name="plugin", binary_package_version="1.0",
                      distro_arch_series_link="https://api.launchpad.net/devel/ubuntu/noble/amd64",
                      pocket="Release", status="Published")
        build_link = "https://api.launchpad.net/devel/~test/+archive/ubuntu/daily/+build/42"
        row = SimpleNamespace(**fields, build_link=build_link, self_link="binary-publication/42")
        archive.getPublishedBinaries.return_value = [row] * 51 + [SimpleNamespace(**fields)]
        with patch("launchpad_desktop.operations.public_session", return_value=lp):
            page = list_binary_publications("test", "daily", 50, Event(), "plugin", "Published")
        archive.getPublishedBinaries.assert_called_once_with(status="Published", binary_name="plugin", exact_match=True)
        self.assertEqual(page.offset, 50)
        self.assertFalse(page.has_next)
        self.assertEqual(page.rows[0].build_link, build_link)
        self.assertEqual(page.rows[0].build_kind, "binary")
        self.assertEqual(page.rows[0].publication_link, "binary-publication/42")
        self.assertEqual(page.rows[0].cells, ("plugin", "1.0", "noble", "amd64", "Release", "Published"))
        self.assertEqual((page.rows[1].build_link, page.rows[1].build_kind), ("", ""))
        lp.load.assert_not_called()


class RecipeTests(unittest.TestCase):
    def test_text_save_and_readback(self):
        first, _, _, _ = client([], [])
        recipe = Mock(recipe_text="old")
        first.load.return_value = recipe
        later, _, _, _ = client([], [])
        later.load.return_value = SimpleNamespace(recipe_text="new")
        self.assertEqual(save_recipe_text("test", (LINK, "old", "new"), Event(),
                                          factory_for(first, later)), LINK)
        recipe.lp_save.assert_called_once()
        self.assertEqual(recipe.recipe_text, "new")

    def test_text_changed_remotely(self):
        first, _, _, _ = client([], [])
        recipe = Mock(recipe_text="different")
        first.load.return_value = recipe
        with self.assertRaises(RecipeChanged):
            save_recipe_text("test", (LINK, "old", "new"), Event(), factory_for(first))
        recipe.lp_save.assert_not_called()

    def test_build_request_returns_server_identity(self):
        first, _, target, series = client([], [])
        recipe = Mock()
        recipe.requestBuild.return_value = SimpleNamespace(self_link=LINK + "/+build/1",
                                                           buildstate="Needs building")
        first.load.return_value = recipe
        result = request_recipe_build("test", (LINK, "daily", "noble"), Event(), factory_for(first))
        recipe.requestBuild.assert_called_once_with(archive=target, distroseries=series, pocket="Release")
        self.assertEqual(result, (LINK + "/+build/1", "Needs building"))

    def test_build_timeout_is_not_retried(self):
        first, _, _, _ = client([], [])
        recipe = Mock()
        recipe.requestBuild.side_effect = TimeoutError()
        first.load.return_value = recipe
        with self.assertRaises(WriteUnconfirmed):
            request_recipe_build("test", (LINK, "daily", "noble"), Event(), factory_for(first))
        recipe.requestBuild.assert_called_once()
        recipe.getPendingBuildInfo.assert_called_once()

    def test_series_and_archive_choices_are_remote_values(self):
        lp, _, _, _ = client([], [])
        lp.people["test"].ppas = [SimpleNamespace(name="daily")]
        lp.distributions["ubuntu"].series = [
            SimpleNamespace(name="noble", active=True),
            SimpleNamespace(name="obsolete", active=False),
        ]
        with patch("launchpad_desktop.operations.public_session", return_value=lp):
            result = read_choices("test", Event())
        self.assertEqual(result.archives, ("daily",))
        self.assertEqual(result.series, ("noble",))


if __name__ == "__main__":
    unittest.main()
