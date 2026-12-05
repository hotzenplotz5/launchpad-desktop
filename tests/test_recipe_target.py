from contextlib import contextmanager
from threading import Event
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

from launchpad_desktop.auth import AccountMismatch, connect_account, forget_account, SERVICE
from launchpad_desktop.launchpad import (
    Cancelled, RecipeChanged, WriteUnconfirmed, read_recipe_details, set_recipe_target,
)

ROOT = "https://api.launchpad.net/devel/~test"
RECIPE = ROOT + "/+recipe/plugin"
OLD = ROOT + "/+archive/ubuntu/stable"
NEW = ROOT + "/+archive/ubuntu/daily"


class RecipeTargetTests(unittest.TestCase):
    def make_sessions(self, before=OLD, after=NEW, error=None):
        recipe = Mock(daily_build_archive_link=before)
        recipe.lp_save.side_effect = error
        archive = SimpleNamespace(self_link=NEW)
        first = Mock()
        first.load.side_effect = lambda link: recipe if link == RECIPE else archive
        second = Mock()
        second.load.return_value = SimpleNamespace(daily_build_archive_link=after)
        sessions = iter([first, second])
        calls = []

        @contextmanager
        def factory(account):
            calls.append(account)
            yield next(sessions)

        return factory, recipe, archive, calls

    def test_details_use_real_archive_links(self):
        recipe = SimpleNamespace(name="plugin", self_link=RECIPE, daily_build_archive_link=OLD,
                                 recipe_text="recipe content", build_daily=True)
        client = Mock()
        client.load.return_value = recipe
        client.people = {"test": SimpleNamespace(ppas=[SimpleNamespace(name="daily", self_link=NEW)])}
        with patch("launchpad_desktop.launchpad.public_session", return_value=client):
            details = read_recipe_details("test", RECIPE, Event())
        self.assertEqual(details.current_target, OLD)
        self.assertEqual(details.targets[0].link, NEW)
        self.assertEqual(details.text, "recipe content")

    def test_successful_update_and_fresh_readback(self):
        factory, recipe, archive, calls = self.make_sessions()
        self.assertEqual(set_recipe_target("test", (RECIPE, OLD, NEW), Event(), factory), NEW)
        self.assertIs(recipe.daily_build_archive, archive)
        recipe.lp_save.assert_called_once_with()
        self.assertEqual(calls, ["test", "test"])

    def test_no_write_when_target_already_matches(self):
        factory, recipe, _, calls = self.make_sessions(before=NEW)
        self.assertEqual(set_recipe_target("test", (RECIPE, OLD, NEW), Event(), factory), NEW)
        recipe.lp_save.assert_not_called()
        self.assertEqual(calls, ["test"])

    def test_changed_remote_target_is_not_overwritten(self):
        factory, recipe, _, calls = self.make_sessions(before=OLD + "-other")
        with self.assertRaises(RecipeChanged):
            set_recipe_target("test", (RECIPE, OLD, NEW), Event(), factory)
        recipe.lp_save.assert_not_called()
        self.assertEqual(calls, ["test"])

    def test_timeout_after_commit_verified_without_retry(self):
        factory, recipe, _, calls = self.make_sessions(error=TimeoutError())
        self.assertEqual(set_recipe_target("test", (RECIPE, OLD, NEW), Event(), factory), NEW)
        recipe.lp_save.assert_called_once_with()
        self.assertEqual(calls, ["test", "test"])

    def test_timeout_before_commit_is_unconfirmed(self):
        factory, recipe, _, calls = self.make_sessions(after=OLD, error=TimeoutError())
        with self.assertRaises(WriteUnconfirmed):
            set_recipe_target("test", (RECIPE, OLD, NEW), Event(), factory)
        recipe.lp_save.assert_called_once_with()
        self.assertEqual(calls, ["test", "test"])

    def test_reject_foreign_link_before_auth(self):
        factory = Mock()
        with self.assertRaises(ValueError):
            set_recipe_target("test", (RECIPE, OLD, "https://example.org/archive"), Event(), factory)
        factory.assert_not_called()

    def test_cancel_before_write(self):
        factory = Mock()
        cancelled = Event()
        cancelled.set()
        with self.assertRaises(Cancelled):
            set_recipe_target("test", (RECIPE, OLD, NEW), cancelled, factory)
        factory.assert_not_called()


class AccountTests(unittest.TestCase):
    def test_resume_without_token_does_not_open_browser(self):
        with patch("launchpad_desktop.auth.load_credentials", return_value=None), patch(
                "launchpad_desktop.auth.authorize") as authorize:
            self.assertFalse(connect_account("test", False, Event(), Mock()))
            authorize.assert_not_called()

    def test_wrong_identity_is_never_saved(self):
        @contextmanager
        def session(credentials):
            yield SimpleNamespace(me=SimpleNamespace(name="other"))

        with patch("launchpad_desktop.auth.load_credentials", return_value=None), patch(
                "launchpad_desktop.auth.authorize", return_value=object()), patch(
                "launchpad_desktop.auth.session", session), patch(
                "launchpad_desktop.auth.save_credentials") as save:
            with self.assertRaises(AccountMismatch):
                connect_account("test", True, Event(), Mock())
            save.assert_not_called()

    def test_login_saves_only_after_identity_check(self):
        credentials = object()
        store = Mock()

        @contextmanager
        def session(value):
            self.assertIs(value, credentials)
            yield SimpleNamespace(me=SimpleNamespace(name="test"))

        with patch("launchpad_desktop.auth.load_credentials", return_value=None), patch(
                "launchpad_desktop.auth.authorize", return_value=credentials), patch(
                "launchpad_desktop.auth.session", session), patch(
                "launchpad_desktop.auth.save_credentials") as save:
            self.assertTrue(connect_account("test", True, Event(), store))
            save.assert_called_once_with("test", credentials, store)

    def test_logout_touches_only_application_entry(self):
        store = Mock()
        store.get_password.return_value = "dummy"
        forget_account("test", store)
        store.delete_password.assert_called_once_with(SERVICE, "test")


if __name__ == "__main__":
    unittest.main()
