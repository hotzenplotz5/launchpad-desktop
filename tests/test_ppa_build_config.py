from contextlib import contextmanager
from threading import Event
from types import SimpleNamespace as NS
from unittest import TestCase
from unittest.mock import Mock, patch

from launchpad_desktop.launchpad import RecipeChanged, WriteUnconfirmed
from launchpad_desktop.ppa_build_config import (
    ArchitectureInfo, DependencyChange, change_dependency, read_architectures, save_architectures,
)
from launchpad_desktop.recipe_admin import NameAlreadyUsed

BASE = "https://api.launchpad.net/devel/"
TARGET = BASE + "~owner/ubuntu/+archive/daily"
SOURCE = BASE + "~other/ubuntu/+archive/libs"


class BuildConfigTests(TestCase):
    def setUp(self):
        self.cancel = Event()
        self.amd = NS(name="amd64", restricted=False, supports_virtualized=True)
        self.arm = NS(name="arm64", restricted=False, supports_virtualized=True)
        self.before = ArchitectureInfo("daily", TARGET, ("amd64",), (("amd64", True), ("arm64", True)))
        self.signature = (SOURCE, "Release", "main", "500")

    def entry(self, priority=500):
        return NS(archive_link=TARGET, dependency_link=SOURCE, pocket="Release", component_name="main",
                  pin_priority=priority, lp_save=Mock())

    def archive(self, processors=None, entry=None):
        return NS(name="daily", self_link=TARGET, owner_link="person", distribution_link="ubuntu",
                  private=False, processors=processors or [self.amd], setProcessors=Mock(),
                  getArchiveDependency=Mock(return_value=entry), addArchiveDependency=Mock(), removeArchiveDependency=Mock())

    def session(self, archive):
        source = NS(name="libs", self_link=SOURCE, owner_link="other-person", distribution_link="ubuntu", private=False)
        processors = Mock()
        processors.getByName.side_effect = lambda name: {"amd64": self.amd, "arm64": self.arm}[name]
        return NS(people={"owner": NS(self_link="person", getPPAByName=Mock(return_value=archive)),
                          "other": NS(self_link="other-person", getPPAByName=Mock(return_value=source))},
                  distributions={"ubuntu": NS(self_link="ubuntu")}, processors=processors)

    def factory(self, *archives):
        sessions = iter(self.session(a) for a in archives)
        @contextmanager
        def open_session(account):
            yield next(sessions)
        return open_session

    def request(self, action, previous=None, priority=500):
        return DependencyChange("daily", TARGET, action, SOURCE, priority=priority, previous=previous)

    def test_architecture_options(self):
        lp = self.session(self.archive())
        lp.processors = [self.arm, self.amd]
        with patch("launchpad_desktop.ppa_build_config.public_session", return_value=lp):
            self.assertEqual(read_architectures("owner", "daily", self.cancel), self.before)

    def test_architecture_save_exact_objects_and_readback(self):
        old = self.archive()
        self.assertEqual(save_architectures("owner", (self.before, ("arm64", "amd64")), self.cancel,
                                           self.factory(old, self.archive([self.amd, self.arm]))), "daily")
        old.setProcessors.assert_called_once_with(processors=[self.amd, self.arm])

    def test_stale_architecture_no_post(self):
        old = self.archive([self.arm])
        with self.assertRaises(RecipeChanged):
            save_architectures("owner", (self.before, ("amd64", "arm64")), self.cancel, self.factory(old))
        old.setProcessors.assert_not_called()

    def test_add_and_existing_not_overwritten(self):
        old = self.archive()
        self.assertEqual(change_dependency("owner", self.request("add"), self.cancel,
                                          self.factory(old, self.archive(entry=self.entry()))), "daily")
        old.addArchiveDependency.assert_called_once()
        self.assertEqual(old.addArchiveDependency.call_args.kwargs["pin_priority"], 500)
        old = self.archive(entry=self.entry())
        with self.assertRaises(NameAlreadyUsed):
            change_dependency("owner", self.request("add"), self.cancel, self.factory(old))
        old.addArchiveDependency.assert_not_called()

    def test_change_priority_and_remove(self):
        entry = self.entry()
        old = self.archive(entry=entry)
        change_dependency("owner", self.request("priority", self.signature, 1001), self.cancel,
                          self.factory(old, self.archive(entry=self.entry(1001))))
        entry.lp_save.assert_called_once_with()
        self.assertEqual(entry.pin_priority, 1001)
        old = self.archive(entry=self.entry())
        change_dependency("owner", self.request("remove", self.signature), self.cancel,
                          self.factory(old, self.archive()))
        old.removeArchiveDependency.assert_called_once()

    def test_stale_dependency_and_uncertain_write(self):
        old = self.archive(entry=self.entry(1001))
        with self.assertRaises(RecipeChanged):
            change_dependency("owner", self.request("remove", self.signature), self.cancel, self.factory(old))
        old.removeArchiveDependency.assert_not_called()
        old = self.archive()
        old.addArchiveDependency.side_effect = TimeoutError()
        with self.assertRaises(WriteUnconfirmed):
            change_dependency("owner", self.request("add"), self.cancel, self.factory(old, self.archive()))
        old.addArchiveDependency.assert_called_once()
