from threading import Event
from unittest import TestCase
from unittest.mock import patch
from urllib.error import HTTPError
from launchpad_desktop.repository_delete import preview_repository, delete_repository
from launchpad_desktop.launchpad import RecipeChanged, WriteUnconfirmed

class RepositoryDeleteTests(TestCase):
    def setUp(self):
        self.cancel = Event()
        self.data = {"full_name":"owner/repo", "id":123, "permissions":{"admin":True}}
        p = patch("launchpad_desktop.repository_delete._verified_token", return_value="test")
        p.start()
        self.addCleanup(p.stop)
        p = patch("launchpad_desktop.repository_delete._github_get")
        self.get = p.start()
        self.addCleanup(p.stop)

    def test_preview_read_only_then_exact_delete_and_readback(self):
        self.get.return_value = (self.data, False)
        before = preview_repository("lp", ("github", "owner", "owner/repo"), self.cancel)
        self.assertTrue(before.allowed)
        self.assertEqual(self.get.call_count, 1)
        self.get.side_effect = [(self.data, False), (204, False), HTTPError("https://api.github.com",404,"Not found",{},None)]
        self.assertEqual(delete_repository("lp", before, self.cancel), before)
        self.assertEqual(self.get.call_args_list[-2].kwargs["method"], "DELETE")

    def test_changed_identity_never_deleted(self):
        self.get.return_value = (self.data, False)
        before = preview_repository("lp", ("github","owner","owner/repo"), self.cancel)
        self.get.return_value = ({**self.data,"id":124},False)
        with self.assertRaises(RecipeChanged):
            delete_repository("lp", before, self.cancel)
        self.assertFalse(any(c.kwargs.get("method") == "DELETE" for c in self.get.call_args_list))

    def test_uncertain_delete_never_retried(self):
        self.get.return_value = (self.data, False)
        before = preview_repository("lp", ("github","owner","owner/repo"), self.cancel)
        self.get.side_effect = [(self.data,False), TimeoutError()]
        with self.assertRaises(WriteUnconfirmed):
            delete_repository("lp", before, self.cancel)
        self.assertEqual(sum(c.kwargs.get("method") == "DELETE" for c in self.get.call_args_list),1)

    def test_launchpad_exact_id_and_fresh_readback(self):
        from contextlib import contextmanager
        from types import SimpleNamespace as NS
        from unittest.mock import Mock
        target = "https://api.launchpad.net/devel/~lp/project/+git/repo"
        repo = NS(self_link=target, resource_type_link="https://api.launchpad.net/devel/#git_repository",
                  id=789, unique_name="~lp/project/+git/repo",
                  canBeDeleted=Mock(return_value=True), lp_delete=Mock())
        missing = NS(lp_refresh=Mock(side_effect=HTTPError(target,404,"Not found",{},None)))
        sessions = iter([NS(load=Mock(return_value=repo)), NS(load=Mock(return_value=repo)),
                         NS(load=Mock(return_value=missing))])
        @contextmanager
        def factory(account):
            self.assertEqual(account, "lp")
            yield next(sessions)
        before = preview_repository("lp", ("launchpad","lp",target), self.cancel, factory)
        self.assertEqual(before.identity, "789")
        self.assertEqual(delete_repository("lp", before, self.cancel, factory), before)
        repo.lp_delete.assert_called_once_with()
        missing.lp_refresh.assert_called_once_with()

    def test_launchpad_replaced_resource_or_merge_proposals_never_deleted(self):
        from contextlib import contextmanager
        from types import SimpleNamespace as NS
        from unittest.mock import Mock
        target = "https://api.launchpad.net/devel/~lp/project/+git/repo"
        repo = NS(self_link=target, resource_type_link="https://api.launchpad.net/devel/#git_repository",
                  id=789, unique_name="~lp/project/+git/repo",
                  canBeDeleted=Mock(return_value=True), lp_delete=Mock())
        @contextmanager
        def factory(account):
            yield NS(load=Mock(return_value=repo))
        before = preview_repository("lp", ("launchpad","lp",target), self.cancel, factory)
        repo.id = 790
        with self.assertRaises(RecipeChanged):
            delete_repository("lp", before, self.cancel, factory)
        repo.id = 789
        repo.canBeDeleted.return_value = False
        with self.assertRaises(RecipeChanged):
            delete_repository("lp", before, self.cancel, factory)
        repo.lp_delete.assert_not_called()
