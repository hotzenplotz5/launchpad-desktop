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


class LaunchpadBugPageTests(unittest.TestCase):
    def test_project_and_ppa_bug_pages_are_bounded_and_scope_specific(self):
        from types import SimpleNamespace
        from threading import Event
        from unittest.mock import patch, Mock
        from launchpad_desktop.launchpad import launchpad_bug_page, launchpad_bug_detail, RecipeChanged
        base = "https://api.launchpad.net/devel/"
        event = Event()
        target = base + "demo"
        task = SimpleNamespace(self_link=target + "/+bug/7", bug_link=base + "bugs/7",
                               target_link=target, title="Build fails", bug_target_display_name="Demo",
                               status="New", importance="High", assignee_link=None, milestone_link=None)
        project = SimpleNamespace(name="demo", searchTasks=Mock(return_value=[task]))
        ppa = SimpleNamespace(name="testing", owner_link=base + "~owner",
                              searchTasks=Mock(return_value=[task]))
        person = SimpleNamespace(getPPAByName=Mock(return_value=ppa))
        bug = SimpleNamespace(self_link=base + "bugs/7", id=7, tags=["build"],
                              owner_link=base + "~dev", date_last_updated="now", message_count=1,
                              description="Details", messages=[SimpleNamespace(visible=True, date_deleted=None,
                              content="Comment", owner_link=base + "~dev", date_created="now", subject="Reply")])
        lp = SimpleNamespace(projects={"demo": project}, people={"owner": person},
                             load=Mock(side_effect={task.self_link: task, bug.self_link: bug}.__getitem__))
        with patch("launchpad_desktop.launchpad.public_session", return_value=lp):
            page = launchpad_bug_page("project", "demo", "open", 0, event)
            self.assertEqual(page.rows[0].cells[:2], ("Build fails", "7"))
            project.searchTasks.assert_called_once_with()
            lp.load.assert_not_called()
            launchpad_bug_page("ppa", "owner/testing", "all", 0, event)
            person.getPPAByName.assert_called_once_with(name="testing")
            self.assertIn("Fix Released", ppa.searchTasks.call_args.kwargs["status"])
            identity = page.rows[0].bug_identity
            detail = launchpad_bug_detail(identity, "lp_bug_detail", 0, event)
            self.assertEqual(detail.rows[0].action_steps, ("Details",))
            comments = launchpad_bug_detail(identity, "lp_bug_comments", 0, event)
            self.assertEqual(comments.rows[0].action_steps, ("Comment",))
            task.target_link = base + "other"
            with self.assertRaises(RecipeChanged):
                launchpad_bug_detail(identity, "lp_bug_detail", 0, event)


class LaunchpadBugWriteTests(unittest.TestCase):
    def test_authenticated_bug_task_write_and_stale_state(self):
        from contextlib import contextmanager
        from types import SimpleNamespace
        from threading import Event
        from unittest.mock import patch, Mock
        from launchpad_desktop.launchpad import launchpad_bug_detail, write_launchpad_bug, RecipeChanged
        base = "https://api.launchpad.net/devel/"
        identity = (base + "demo/+bug/7", base + "bugs/7", base + "demo")
        task = SimpleNamespace(self_link=identity[0], bug_link=identity[1], target_link=identity[2],
                               title="Bug", bug_target_display_name="Demo", status="New",
                               importance="Low", assignee_link=None, milestone_link=None, lp_save=Mock())
        bug = SimpleNamespace(self_link=identity[1], id=7, title="Bug", description="Details",
                              tags=[], owner_link=base + "~dev", date_last_updated="now", message_count=0)
        lp = SimpleNamespace(load=Mock(side_effect={identity[0]: task, identity[1]: bug}.__getitem__))
        calls = []
        @contextmanager
        def factory(account):
            calls.append(account)
            yield lp
        event = Event()
        with patch("launchpad_desktop.auth.authenticated_session", side_effect=factory):
            reviewed = launchpad_bug_detail(identity, "lp_bug_detail", 0, event, account="dev").rows[0]
            result = write_launchpad_bug("dev", reviewed, "task",
                                        {"status": "Confirmed", "importance": "High", "assignee": ""}, event)
            self.assertEqual(result.rows[0].cells[3:5], ("Confirmed", "High"))
            self.assertEqual(calls, ["dev", "dev", "dev"])
            task.lp_save.assert_called_once_with()
            with self.assertRaises(RecipeChanged):
                write_launchpad_bug("dev", reviewed, "task",
                                    {"status": "In Progress", "importance": "Low", "assignee": ""}, event)
            task.lp_save.assert_called_once_with()


class LaunchpadBugCreateTests(unittest.TestCase):
    def test_create_project_bug_and_verify_target(self):
        from contextlib import contextmanager
        from types import SimpleNamespace
        from threading import Event
        from unittest.mock import patch, Mock
        from launchpad_desktop.launchpad import create_launchpad_bug, WriteUnconfirmed
        base = "https://api.launchpad.net/devel/"
        target = SimpleNamespace(name="demo", self_link=base + "demo")
        task = SimpleNamespace(self_link=base + "demo/+bug/7", bug_link=base + "bugs/7",
                               target_link=target.self_link, title="Bug", bug_target_display_name="Demo",
                               status="New", importance="Undecided", assignee_link=None, milestone_link=None)
        bug = SimpleNamespace(self_link=task.bug_link, id=7, title="Bug", description="Details",
                              tags=["test"], information_type="Public", owner_link=base + "~dev",
                              date_last_updated="now", message_count=0, bug_tasks=[task])
        lp = SimpleNamespace(projects={"demo": target}, bugs=SimpleNamespace(createBug=Mock(return_value=bug)),
                             load=Mock(side_effect={task.self_link: task, bug.self_link: bug}.__getitem__))
        @contextmanager
        def factory(account):
            self.assertEqual(account, "dev")
            yield lp
        fields = {"title": "Bug", "body": "Details", "tags": "test", "information_type": "Public"}
        with patch("launchpad_desktop.auth.authenticated_session", side_effect=factory):
            result = create_launchpad_bug("dev", ("project", "demo"), fields, Event())
            self.assertEqual(result.rows[0].bug_identity, (task.self_link, bug.self_link, target.self_link))
            lp.bugs.createBug.assert_called_once_with(target=target, title="Bug", description="Details",
                                                       tags=["test"], information_type="Public")
            lp.bugs.createBug.reset_mock()
            with self.assertRaises(ValueError):
                create_launchpad_bug("dev", ("ppa", "dev/testing"), fields, Event())
            lp.bugs.createBug.assert_not_called()
            bug.information_type = "Private"
            with self.assertRaises(WriteUnconfirmed):
                create_launchpad_bug("dev", ("project", "demo"), fields, Event())
            lp.bugs.createBug.assert_called_once()
