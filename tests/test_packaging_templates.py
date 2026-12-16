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
                                      session_factory=lambda: lp, github="owner/vdr-plugin-web",
                                      discover=lambda *args: ((), "abgefragt"))
        self.assertEqual(read.call_count, 2)
        self.assertIn("Zuordnung offen", result.candidates[0].upstream)
        self.assertIn("Erfolgreicher Build", result.candidates[0].build)
        self.assertIn("name_filter=vdr-plugin-web", result.global_url)
        self.assertEqual(result.checked, 2)
        self.assertEqual(result.candidates[0].archive, external.self_link)
        self.assertIn("seahawk1986-hotmail", template_summary(result))
        self.assertIn("Keine Garantie einer vollständigen Launchpad-weiten Inventur", template_summary(result))
        private.getPublishedSources.assert_not_called()
        external.getPublishedSources.assert_called_once_with(
            source_name="vdr-plugin-web", exact_match=True, status="Published")

    def test_selected_target_dependencies_are_preferred(self):
        base = "https://api.launchpad.net/devel/"
        target_link = base + "~mine/+archive/ubuntu/daily"
        dependency_link = base + "~other/+archive/ubuntu/dependency"
        record = NS(source_package_name="demo", archive_link=dependency_link, status="Published",
                    source_package_version="1", distro_series_link="noble", self_link=dependency_link + "/+sourcepub/1",
                    getBuilds=Mock(return_value=[]), hasRestrictedFiles=Mock(return_value=True))
        target = NS(self_link=target_link, private=False, dependencies=[NS(dependency_link=dependency_link)])
        dependency = NS(self_link=dependency_link, private=False, name="dependency", enabled=True,
                        getPublishedSources=Mock(return_value=[record]))
        lp = NS(load=Mock(side_effect={target_link: target, dependency_link: dependency}.__getitem__),
                distributions={}, people={})
        result = search_templates("demo", ("noble",), Event(), owners=(), target_archive=target_link,
                                  session_factory=lambda: lp, discover=lambda *args: ((), "abgefragt"))
        self.assertEqual(result.candidates[0].archive, dependency_link)
        dependency.getPublishedSources.assert_called_once_with(source_name="demo", exact_match=True, status="Published")
        self.assertIn(dependency_link, " ".join(result.notes))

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
                                  session_factory=lambda: lp, discover=lambda *args: ((), "abgefragt"))
        self.assertEqual(result.candidates[0].status, "Superseded")
        self.assertFalse(result.candidates[0].files)
        person.getPPAByName.assert_called_once_with(name="demo")
        self.assertEqual(ppa.getPublishedSources.call_count, 2)

    def test_public_github_templates_pin_files_to_branch_head(self):
        from launchpad_desktop.packaging_templates import (TemplateSearch, search_github_templates,
                                                          preferred_github_sources)
        self.assertEqual(preferred_github_sources("Seahawk1986, yavdr; ~invalid"), ("seahawk1986", "yavdr"))
        source = NS(github="owner/demo", package="demo", head="b" * 40, branch="main")
        candidate = "seahawk1986/demo"
        head = "a" * 40
        def get(path, cancelled, params=None):
            if path == "/repos/owner/demo":
                return {"full_name": "owner/demo", "private": False}, False
            if path == "/repos/" + candidate:
                return {"full_name": candidate, "private": False, "default_branch": "packaging",
                        "parent": {"full_name": "owner/demo", "private": False},
                        "license": {"spdx_id": "GPL-2.0-only"}}, False
            if path.endswith("/branches/packaging"):
                return {"name": "packaging", "commit": {"sha": head}}, False
            raise AssertionError(path)
        with patch("launchpad_desktop.packaging_templates._github_get", side_effect=get), \
             patch("launchpad_desktop.packaging_templates._read_public_file",
                   return_value="example text") as read:
            result = search_github_templates(TemplateSearch((), 0, False), source, "seahawk1986", Event())
        self.assertEqual(len(result.github_candidates), 1)
        self.assertEqual(result.github_candidates[0].head, head)
        self.assertIn("Fork-Herkunft", result.github_candidates[0].upstream)
        self.assertTrue(all(call.args[1] == head for call in read.call_args_list))

    def test_optional_codex_draft_is_advisory_and_uses_source_evidence(self):
        from launchpad_desktop.packaging_templates import TemplateSearch
        from launchpad_desktop.codex_repair import add_packaging_draft
        source = NS(github="owner/demo", package="", head="b" * 40, branch="main",
                    issues=("debian/control fehlt",))
        result = TemplateSearch((), 0, False)
        with patch("launchpad_desktop.packaging_templates.read_packaging_context",
                   return_value=(("CMakeLists.txt", "project(demo)\nAPI_KEY=secret-value"),)), \
             patch("launchpad_desktop.codex_repair.codex_executable", return_value="codex"), \
             patch("launchpad_desktop.codex_repair.access_for", return_value="oauth"), \
             patch("launchpad_desktop.codex_repair.select_model", return_value="model"), \
             patch("launchpad_desktop.codex_repair.run_agent",
                   return_value={"cause": "CMake", "solution": "Debhelper", "patch": "diff", "uncertainty": "check"}) as run:
            draft = add_packaging_draft(result, source, ("noble",), ("client", ""), Event())
        self.assertEqual(draft.proposal_patch, "diff")
        self.assertIn("CMakeLists.txt", run.call_args.args[3])
        self.assertNotIn("secret-value", run.call_args.args[3])
        self.assertEqual(run.call_args.args[1], "oauth")
        self.assertEqual(result.proposal_patch, "")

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

    def test_global_archive_hint_is_api_verified(self):
        from launchpad_desktop.packaging_templates import PublicPPAResults
        parser = PublicPPAResults()
        parser.feed('<input name="name_filter"><a href="/~external/+archive/ubuntu/demo">PPA</a>'
                    '<a href="https://evil.example/~external/+archive/ubuntu/demo">bad</a>')
        link, = parser.archives
        archive = NS(self_link=link, name="demo", private=False, enabled=True)
        archive.getPublishedSources = Mock(return_value=[NS(source_package_name="demo",
            archive_link=link, status="Published", source_package_version="1",
            distro_series_link="noble", self_link=link + "/+sourcepub/1",
            getBuilds=Mock(return_value=[]), hasRestrictedFiles=Mock(return_value=True))])
        lp = NS(distributions={}, people={}, load=Mock(return_value=archive))
        result = search_templates("demo", ("noble",), Event(), session_factory=lambda: lp,
                                  discover=lambda *args: ((link,), "abgefragt"))
        self.assertEqual(result.candidates[0].archive, link)
        self.assertEqual(result.global_state, "abgefragt")
        lp.load.assert_called_once_with(link)

    def test_global_failure_does_not_hide_preferred_results(self):
        from launchpad_desktop.packaging_templates import API
        link = API + "~external/+archive/ubuntu/demo"
        archive = NS(self_link=link, name="demo", private=False, enabled=True)
        archive.getPublishedSources = Mock(return_value=[NS(source_package_name="demo",
            archive_link=link, status="Published", source_package_version="1",
            distro_series_link="noble", self_link=link + "/+sourcepub/1",
            getBuilds=Mock(return_value=[]), hasRestrictedFiles=Mock(return_value=True))])
        lp = NS(distributions={}, people={"external": NS(ppas=[archive])})
        def fail(*args):
            raise OSError()
        result = search_templates("demo", ("noble",), Event(), owners=("external",),
                                  session_factory=lambda: lp, discover=fail)
        self.assertEqual(len(result.candidates), 1)
        self.assertTrue(result.incomplete)
        self.assertEqual(result.global_state, "nicht verfügbar")
