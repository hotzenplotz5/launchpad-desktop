from contextlib import contextmanager
from dataclasses import replace
from threading import Event
from types import SimpleNamespace as NS
from unittest import TestCase
from unittest.mock import Mock, patch

from launchpad_desktop.launchpad import Cancelled, RecipeChanged, WriteUnconfirmed
from launchpad_desktop.ppa_admin import PPAInfo, PPASettings, create_ppa, read_ppa, save_ppa
from launchpad_desktop.recipe_admin import NameAlreadyUsed


class PPAAdminTests(TestCase):
    def setUp(self):
        self.cancel = Event()
        self.settings = PPASettings("Daily", "desc", True, False, False)
        self.before = PPAInfo("daily", "archive", self.settings, "Active")

    def archive(self, **kw):
        values = dict(name="daily", self_link="archive", owner_link="person", distribution_link="ubuntu",
                      private=False, status="Active", processors=[NS(name="amd64")], dependencies=[])
        values.update(vars(self.settings))
        values.update(kw)
        archive = Mock()
        archive.configure_mock(**values)
        return archive

    def session(self, archive):
        person = NS(self_link="person", getPPAByName=Mock(return_value=archive), createPPA=Mock())
        return NS(people={"owner": person}, distributions={"ubuntu": NS(self_link="ubuntu")})

    def factory(self, *sessions):
        values = iter(sessions)
        @contextmanager
        def open_session(account):
            yield next(values)
        return open_session

    def test_read_dependencies_bounded(self):
        dep = NS(dependency_link="other", pocket="Release", component_name="main", pin_priority=100)
        archive = self.archive(dependencies=[dep]*51)
        with patch("launchpad_desktop.ppa_admin.public_session", return_value=self.session(archive)):
            info = read_ppa("owner", "daily", self.cancel)
        self.assertEqual(info.processors, ("amd64",))
        self.assertEqual(info.dependencies[0], ("other", "Release", "main", "100"))
        self.assertEqual(len(info.dependencies), 50)
        self.assertTrue(info.dependencies_more)

    def test_save_only_changed_fields_and_fresh_readback(self):
        old, new = self.archive(), self.archive(description="new")
        result = save_ppa("owner", (self.before, replace(self.settings, description="new")), self.cancel,
                          self.factory(self.session(old), self.session(new)))
        self.assertEqual(result, "daily")
        old.lp_save.assert_called_once_with()
        self.assertEqual(old.description, "new")
        self.assertTrue(old.publish)

    def test_stale_settings_or_wrong_owner_no_write(self):
        for old in (self.archive(description="changed"), self.archive(owner_link="other")):
            with self.assertRaises(RecipeChanged):
                save_ppa("owner", (self.before, replace(self.settings, description="new")), self.cancel,
                         self.factory(self.session(old)))
            old.lp_save.assert_not_called()

    def test_create_public_exact_name_and_duplicate(self):
        initial = self.session(None)
        self.assertEqual(create_ppa("owner", ("daily", "Daily", "desc"), self.cancel,
                                    self.factory(initial, self.session(self.archive()))), "daily")
        initial.people["owner"].createPPA.assert_called_once_with(name="daily", displayname="Daily",
            description="desc", distribution=initial.distributions["ubuntu"], private=False)
        existing = self.session(self.archive())
        with self.assertRaises(NameAlreadyUsed):
            create_ppa("owner", ("daily", "Daily", "desc"), self.cancel, self.factory(existing))
        existing.people["owner"].createPPA.assert_not_called()

    def test_ambiguous_write_never_repeated(self):
        old = self.archive()
        old.lp_save.side_effect = TimeoutError()
        with self.assertRaises(WriteUnconfirmed):
            save_ppa("owner", (self.before, replace(self.settings, publish=False)), self.cancel,
                     self.factory(self.session(old), self.session(self.archive())))
        old.lp_save.assert_called_once_with()

    def test_cancel_before_network(self):
        self.cancel.set()
        with patch("launchpad_desktop.ppa_admin.public_session") as session:
            with self.assertRaises(Cancelled):
                read_ppa("owner", "daily", self.cancel)
            session.assert_not_called()
