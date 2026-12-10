from threading import Event
from types import SimpleNamespace as NS
from unittest import TestCase
from unittest.mock import Mock, patch

from launchpad_desktop.launchpad import Cancelled
from launchpad_desktop.packaging_templates import search_templates, template_summary, preferred_sources


class TemplateSearchTests(TestCase):
    def test_external_ppa_and_ubuntu_candidates(self):
        def archive(name, link, private=False):
            a = NS(name=name, self_link=link, private=private, enabled=True)
            a.getPublishedSources = Mock(return_value=[
                NS(source_package_name="vdr-plugin-web", archive_link=link,
                   status="Published", source_package_version="1",
                   distro_series_link="noble", self_link=link + "/source",
                   getBuilds=Mock(return_value=[NS(buildstate="Successfully built")]),
                   hasRestrictedFiles=Mock(return_value=False))])
            return a
        base = "https://api.launchpad.net/devel/"
        external = archive("vdr-2.8.4", base + "~seahawk1986-hotmail/+archive/ubuntu/vdr-2.8.4")
        private = archive("private", base + "private", True)
        ubuntu = archive("primary", base + "ubuntu/+archive/primary")
        lp = NS(people={"seahawk1986-hotmail": NS(ppas=[external, private]),
                        "yavdr": NS(ppas=[])},
                distributions={"ubuntu": NS(main_archive=ubuntu)})
        with patch("launchpad_desktop.packaging_templates.read_source_packaging",
                   return_value={"debian/control": "Homepage: https://github.com/other/demo\n",
                                 "debian/rules": "rules"}) as read:
            result = search_templates("vdr-plugin-web", ("noble",), Event(),
                                      session_factory=lambda: lp, github="owner/vdr-plugin-web")
        self.assertEqual(read.call_count, 2)
        self.assertIn("Zuordnung offen", result.candidates[0].upstream)
        self.assertIn("Erfolgreicher Build", result.candidates[0].build)
        self.assertIn("name_filter=vdr-plugin-web", result.global_url)
        self.assertEqual(result.checked, 2)
        self.assertEqual(result.candidates[0].archive, external.self_link)
        self.assertIn("seahawk1986-hotmail", template_summary(result))
        self.assertIn("keine Launchpad-weite Vollsuche", template_summary(result))
        private.getPublishedSources.assert_not_called()
        external.getPublishedSources.assert_called_once_with(
            source_name="vdr-plugin-web", exact_match=True, status="Published")

    def test_configured_sources_and_historical_fallback(self):
        self.assertEqual(preferred_sources("ppa:Seahawk1986-hotmail/vdr-2.8.4, yavdr; ~yavdr"),
                         ("seahawk1986-hotmail/vdr-2.8.4", "yavdr"))
        self.assertEqual(preferred_sources(""), ())
        base = "https://api.launchpad.net/devel/"
        link = base + "~other/+archive/ubuntu/demo"
        ppa = NS(name="demo", self_link=link, private=False, enabled=True)
        old = NS(source_package_name="demo", source_package_version="1",
                 archive_link=link, status="Superseded", distro_series_link=base+"ubuntu/noble",
                 self_link=link+"/+sourcepub/1", getBuilds=Mock(return_value=[]),
                 hasRestrictedFiles=Mock(return_value=True))
        ppa.getPublishedSources = Mock(side_effect=[[], [old]])
        person = NS(getPPAByName=Mock(return_value=ppa))
        lp = NS(distributions={}, people={"other": person})
        result = search_templates("demo", ("noble",), Event(), owners=("other/demo",),
                                  session_factory=lambda: lp)
        self.assertEqual(result.candidates[0].status, "Superseded")
        self.assertFalse(result.candidates[0].files)
        person.getPPAByName.assert_called_once_with(name="demo")
        self.assertEqual(ppa.getPublishedSources.call_count, 2)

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
