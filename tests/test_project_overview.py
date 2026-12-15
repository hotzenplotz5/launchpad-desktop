from threading import Event
from types import SimpleNamespace as NS
from unittest import TestCase
from unittest.mock import patch
from urllib.error import HTTPError

from launchpad_desktop.launchpad import Cancelled
from launchpad_desktop.project_overview import github_source_name, project_overview, UNKNOWN


BASE = "https://api.launchpad.net/devel/"
A = "a" * 40
B = "b" * 40


class ProjectOverviewTests(TestCase):
    def fixture(self, url="https://github.com/owner/source.git", imported=A, head=A, base=True):
        recipe = NS(name="unrelated-recipe-name", self_link=BASE+"recipe", build_daily=True,
                    daily_build_archive_link=BASE+"archive", distroseries=[BASE+"ubuntu/noble"],
                    deb_version_template="{git-commit}", base_git_repository_link=BASE+"repo" if base else None,
                    last_build_link=BASE+"build", builds=[NS(buildstate="Failed to build",
                    archive_link=BASE+"archive", distro_series_link=BASE+"ubuntu/noble",
                    datebuilt=None, datecreated="2026-12-05", self_link=BASE+"build")])
        repo = NS(target_link=BASE+"project", repository_type="Imported", default_branch="refs/heads/packaging",
                  getRefByPath=lambda path: NS(commit_sha1=imported), code_import_link=BASE+"import")
        entry = NS(url=url, review_status="Reviewed", date_last_successful="2026-12-05")
        lp = NS(load={BASE+"recipe": recipe, BASE+"repo": repo, BASE+"import": entry}.__getitem__)
        def github(path, cancelled):
            if path == "/repos/owner/source":
                return {"full_name":"owner/source", "fork":True, "parent":{"full_name":"upstream/source"}, "default_branch":"main"}, False
            if path == "/repos/owner/source/branches/packaging":
                return {"name":"packaging", "commit":{"sha":head}}, False
            raise AssertionError(path)
        return lp, github

    def run_overview(self, lp, github):
        with patch("launchpad_desktop.project_overview.public_session", return_value=lp), patch("launchpad_desktop.project_overview._github_get", side_effect=github) as get:
            page = project_overview(BASE+"recipe", Event())
        return {r.cells[0]:r.cells[1] for r in page.rows}, get.call_count

    def test_exact_url_only(self):
        self.assertEqual(github_source_name("https://github.com/owner/repo.git"), "owner/repo")
        for url in ("https://github.com.evil.test/owner/repo", "https://user:token@github.com/owner/repo", "https://github.com/owner/repo/tree/main", "https://github.com/owner/repo?token=secret", "https://github.com/owner/..", "https://gitlab.com/owner/repo"):
            with self.subTest(url=url):
                self.assertEqual(github_source_name(url), "")

    def test_explicit_chain_and_same_ref_not_build_proof(self):
        rows, calls = self.run_overview(*self.fixture())
        self.assertEqual(calls, 2)
        self.assertEqual(rows["GitHub-Repository"], "owner/source")
        self.assertEqual(rows["GitHub-Upstream"], "upstream/source")
        self.assertEqual(rows["HEAD / Launchpad-Ref"], "Identisch")
        self.assertEqual(rows["Gebauter Git-Commit"], UNKNOWN)
        self.assertIn("Failed to build", rows["Recipe-Build"])

    def test_selected_recipe_configuration_compares_local_targets_without_claiming_publication(self):
        from launchpad_desktop.project_profiles import PackageExpectation
        lp, github = self.fixture()
        recipe = lp.load(BASE+"recipe")
        repo = lp.load(BASE+"repo")
        entry = lp.load(BASE+"import")
        recipe.daily_build_archive_link = BASE+"~owner/+archive/ubuntu/daily"
        recipe.recipe_text = "# git-build-recipe format 0.4 deb-version {git-commit}\nlp:~owner/project/+git/source feature/test"
        # A historical build may target a series no longer configured.
        recipe.builds[0].distro_series_link = BASE+"ubuntu/jammy"
        repo.self_link = BASE+"repo"
        repo.unique_name = "~owner/project/+git/source"
        entry.self_link = BASE+"import"
        entry.git_repository_link = BASE+"repo"
        planned = (("Matching", PackageExpectation("owner/source", "package", recipe.name, "owner/daily", "noble", "feature/test")),
                   ("Other branch", PackageExpectation("owner/source", "package", recipe.name, "owner/daily", "noble", "main")),
                   ("Wrong series", PackageExpectation("owner/source", "package", recipe.name, "owner/daily", "jammy", "feature/test")),
                   ("Wrong source", PackageExpectation("other/source", "package", recipe.name, "owner/daily", "noble", "feature/test")))
        with patch("launchpad_desktop.project_overview.public_session", return_value=lp), patch("launchpad_desktop.project_overview._github_get", side_effect=github):
            page = project_overview(BASE+"recipe", Event(), planned=planned)
        self.assertIn(("Rezept-Basisbranch", "feature/test"), [r.cells[:2] for r in page.rows])
        actual = [r.cells[1] for r in page.rows if r.cells[0].startswith("Soll/Ist")]
        self.assertEqual(actual, ["Konfiguration stimmt überein", "Abweichung: Branch feature/test",
                                  "Abweichung: PPA / Ubuntu-Serie", "Offen: GitHub-Importquelle nicht für Soll-Repository bestätigt"])
        self.assertIn(("Gebauter Git-Commit", UNKNOWN), [r.cells[:2] for r in page.rows])

    def test_different_and_invalid_sha(self):
        rows, _ = self.run_overview(*self.fixture(head=B))
        self.assertEqual(rows["HEAD / Launchpad-Ref"], "Unterschiedlich")
        rows, _ = self.run_overview(*self.fixture(head="abc123"))
        self.assertEqual(rows["HEAD / Launchpad-Ref"], UNKNOWN)

    def test_no_name_guess(self):
        for lp, github in (self.fixture(url="https://gitlab.com/owner/source"), self.fixture(base=False)):
            rows, calls = self.run_overview(lp, github)
            self.assertEqual(calls, 0)
            self.assertEqual(rows["GitHub-Importquelle"], UNKNOWN)
            self.assertIn("Failed to build", rows["Recipe-Build"])

    def test_github_error_preserves_launchpad(self):
        lp, _ = self.fixture()
        def unavailable(*args):
            raise HTTPError("https://api.github.com", 403, "Forbidden", {}, None)
        rows, calls = self.run_overview(lp, unavailable)
        self.assertEqual(calls, 1)
        self.assertEqual(rows["GitHub-Repository"], UNKNOWN)
        self.assertEqual(rows["Launchpad-Ref-Commit"], A)
        self.assertIn("Failed to build", rows["Recipe-Build"])

    def test_cancellation(self):
        cancelled = Event()
        cancelled.set()
        with patch("launchpad_desktop.project_overview.public_session") as session:
            with self.assertRaises(Cancelled):
                project_overview(BASE+"recipe", cancelled)
            session.assert_not_called()
