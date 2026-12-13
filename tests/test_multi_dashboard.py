from threading import Event
from types import SimpleNamespace as NS
from unittest import TestCase
from unittest.mock import Mock, patch

from launchpad_desktop.launchpad import Cancelled
from launchpad_desktop.multi_dashboard import multi_dashboard


class MultiDashboardTests(TestCase):
    def setUp(self):
        self.cancel = Event()
        self.archives = {}
        self.session = NS()
        p = patch("launchpad_desktop.multi_dashboard.public_session", return_value=self.session)
        self.session_mock = p.start()
        self.addCleanup(p.stop)
        p = patch("launchpad_desktop.multi_dashboard._lookup", side_effect=lambda lp, account, name: self.archives[name])
        self.lookup = p.start()
        self.addCleanup(p.stop)

    def archive(self, name, counts=None, size=1):
        records = [NS(source_package_name="pkg", source_package_version="1", distro_series_link="/noble",
                      arch_tag="amd64", buildstate="Failed to build", datecreated="now", build_log_url="log",
                      upload_log_url=None, self_link=f"{name}/build/{i}") for i in range(size)]
        archive = NS(private=False, getBuildCounters=Mock(return_value=counts if counts is not None else
                     dict(total=10, pending=2, failed=1, succeeded=7, superseded=0)), getBuildRecords=Mock(return_value=records))
        self.archives[name] = archive
        return archive

    def test_selected_archives_sum_and_filter(self):
        a, b = self.archive("a"), self.archive("b")
        page = multi_dashboard("owner", ("a", "b", "a"), 0, self.cancel, "Failed to build")
        self.assertEqual(page.dashboard_metrics.values, (20, 4, 2, 14, 0))
        self.assertEqual([r.cells[-1] for r in page.rows], ["a", "b"])
        self.assertEqual(page.rows[1].build_link, "b/build/0")
        self.assertEqual(page.rows[1].log_url, "log")
        for archive in (a, b):
            archive.getBuildCounters.assert_called_once_with(include_needsbuild=True)
            archive.getBuildRecords.assert_called_once_with(build_state="Failed to build")
        self.assertEqual(self.lookup.call_count, 2)

    def test_current_view_filters_after_version_resolution_and_keeps_archives_separate(self):
        a, b = self.archive("a"), self.archive("b")
        older = a.getBuildRecords.return_value[0]
        newer = NS(**vars(older))
        newer.source_package_version = "2"
        newer.self_link = "a/build/2"
        newer.buildstate = "Successfully built"
        a.getBuildRecords.return_value = [older, newer]
        page = multi_dashboard("owner", ("a", "b"), 0, self.cancel, "Failed to build", current=True)
        self.assertEqual([r.build_link for r in page.rows], ["b/build/0"])
        self.assertEqual(page.dashboard_metrics.values, (2, 0, 1, 1, 1))
        self.assertTrue(page.dashboard_metrics.current)
        a.getBuildRecords.assert_called_once_with()
        b.getBuildRecords.assert_called_once_with()

    def test_current_project_activity_keeps_same_named_ppas_of_different_owners(self):
        archive = self.archive("daily")
        other = self.archive("other")
        self.lookup.side_effect = lambda lp, owner, name: {"first": archive, "second": other}[owner]
        page = multi_dashboard("actor", ("first/daily", "second/daily", "first/daily"),
                               0, self.cancel, current=True, qualified=True)
        self.assertEqual([r.cells[-1] for r in page.rows], ["first/daily", "second/daily"])
        self.assertEqual(page.dashboard_metrics.values, (2, 0, 2, 0, 0))
        self.assertEqual([call.args[1:] for call in self.lookup.call_args_list],
                         [("first", "daily"), ("second", "daily")])
        with self.assertRaises(ValueError):
            multi_dashboard("actor", ("daily",), 0, self.cancel, current=True, qualified=True)

    def test_bounded_groups_and_rows(self):
        names = tuple(str(i) for i in range(7))
        for name in names:
            self.archive(name, size=20)
        page = multi_dashboard("owner", names, 0, self.cancel)
        self.assertEqual(len(page.rows), 50)
        self.assertTrue(page.has_next)
        self.assertIn("weitere vorhanden", page.summary)
        self.archives["5"].getBuildRecords.assert_not_called()
        second = multi_dashboard("owner", names, 50, self.cancel)
        self.assertEqual(len(second.rows), 20)
        self.assertFalse(second.has_next)
        self.assertEqual(second.dashboard_metrics.values[0], 20)

    def test_missing_counter_not_zero(self):
        self.archive("a")
        self.archive("b", counts={"total": 8})
        page = multi_dashboard("owner", ("a", "b"), 0, self.cancel)
        self.assertEqual(page.dashboard_metrics.values, (18, None, None, None, None))

    def test_partial_failure_keeps_other_archive_and_counter(self):
        a = self.archive("a")
        a.getBuildRecords.side_effect = TimeoutError()
        self.archive("b")
        page = multi_dashboard("owner", ("a", "missing", "b"), 0, self.cancel)
        self.assertEqual([r.cells[-1] for r in page.rows], ["b"])
        self.assertEqual(page.dashboard_metrics.values, (None,) * 5)
        self.assertIn("Build-Liste: TimeoutError", page.summary)
        self.assertIn("Archiv: KeyError", page.summary)

    def test_counter_failure_keeps_rows(self):
        a = self.archive("a")
        a.getBuildCounters.side_effect = TimeoutError()
        page = multi_dashboard("owner", ("a",), 0, self.cancel)
        self.assertEqual(len(page.rows), 1)
        self.assertEqual(page.dashboard_metrics.values, (None,) * 5)
        self.assertIn("Zähler: TimeoutError", page.summary)

    def test_cancel_before_and_between_requests(self):
        self.cancel.set()
        with self.assertRaises(Cancelled):
            multi_dashboard("owner", ("a",), 0, self.cancel)
        self.session_mock.assert_not_called()
        self.cancel.clear()
        a = self.archive("a")
        def stop(**kwargs):
            self.cancel.set()
            return {}
        a.getBuildCounters.side_effect = stop
        with self.assertRaises(Cancelled):
            multi_dashboard("owner", ("a", "b"), 0, self.cancel)
        a.getBuildRecords.assert_not_called()
        self.assertEqual(self.lookup.call_count, 1)
