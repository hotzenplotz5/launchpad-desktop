from threading import Event
from types import SimpleNamespace as NS
from unittest import TestCase
from unittest.mock import Mock

from launchpad_desktop.launchpad import Cancelled
from launchpad_desktop.packaging_templates import search_templates, template_summary


class TemplateSearchTests(TestCase):
    def test_external_ppa_and_ubuntu_candidates(self):
        def archive(name, link, private=False):
            a = NS(name=name, self_link=link, private=private, enabled=True)
            a.getPublishedSources = Mock(return_value=[
                NS(source_package_name="vdr-plugin-web", archive_link=link,
                   status="Published", source_package_version="1",
                   distro_series_link="noble", self_link=link + "/source")])
            return a
        base = "https://api.launchpad.net/devel/"
        external = archive("vdr-2.8.4", base + "~seahawk1986-hotmail/+archive/ubuntu/vdr-2.8.4")
        private = archive("private", base + "private", True)
        ubuntu = archive("primary", base + "ubuntu/+archive/primary")
        lp = NS(people={"seahawk1986-hotmail": NS(ppas=[external, private]),
                        "yavdr": NS(ppas=[])},
                distributions={"ubuntu": NS(main_archive=ubuntu)})
        result = search_templates("vdr-plugin-web", ("noble",), Event(), session_factory=lambda: lp)
        self.assertEqual(result.checked, 2)
        self.assertEqual(result.candidates[0].archive, external.self_link)
        self.assertIn("seahawk1986-hotmail", template_summary(result))
        self.assertIn("keine Launchpad-weite Vollsuche", template_summary(result))
        private.getPublishedSources.assert_not_called()
        external.getPublishedSources.assert_called_once_with(
            source_name="vdr-plugin-web", exact_match=True, status="Published")

    def test_unavailable_is_not_global_no_match(self):
        def unavailable():
            raise OSError()
        result = search_templates("demo", (), Event(), session_factory=unavailable)
        self.assertTrue(result.incomplete)
        self.assertEqual(result.checked, 0)
        cancelled = Event()
        cancelled.set()
        with self.assertRaises(Cancelled):
            search_templates("demo", (), cancelled, session_factory=unavailable)
