import unittest
from threading import Event
from unittest.mock import patch
from launchpad_desktop.launchpad import DetailRow
from launchpad_desktop.repository_delete import DeletePreview
from remote_views import Request, CreateRow, DeleteRow, command_options, execute_command


class RepositoryCommands(unittest.TestCase):
    def test_create_and_archive(self):
        req = Request("github_owner", "alice", "repositories", github_account="alice")
        row = CreateRow(("New repository",))
        self.assertEqual(command_options(req, row, github_actor="bob"), [])
        with patch("remote_views.create_github_repository", return_value=("alice/new", True)) as adapter:
            cancel = Event()
            execute_command(req, row, "create_repo", "alice", "new", '{"private":true,"auto_init":false,"description":"d"}', cancel)
            adapter.assert_called_once_with("alice", "new", "d", True, False, cancel)
        row = DetailRow(("alice/repo", "d", "main", "Eigenständig", "Privat", "Aktiv"), github_name="alice/repo")
        with patch("remote_views.change_github_archived", return_value=("alice/repo", True)) as adapter:
            execute_command(req, row, "archive_repo", "alice", "", "", cancel)
            adapter.assert_called_once_with("alice", "alice/repo", False, True, cancel)

    def test_delete_requires_review_and_exact_confirmation(self):
        req = Request("github", "alice/repo", "delete_preview", github_account="alice")
        before = DeletePreview("github", "alice", "alice/repo", "alice/repo", "7", True, "warning")
        row = DeleteRow(("alice/repo", "warning"), reviewed=before)
        with patch("remote_views.delete_repository", return_value=before) as adapter:
            cancel = Event()
            for actor, name, flag in [("bob", "alice/repo", "confirmed"), ("alice", "repo", "confirmed"), ("alice", "alice/repo", "")]:
                with self.assertRaises(ValueError):
                    execute_command(req, row, "delete_repo", actor, name, flag, cancel)
            adapter.assert_not_called()
            execute_command(req, row, "delete_repo", "alice", "alice/repo", "confirmed", cancel)
            adapter.assert_called_once_with("alice", before, cancel)
