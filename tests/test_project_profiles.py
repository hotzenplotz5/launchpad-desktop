from unittest import TestCase
from launchpad_desktop.project_profiles import profile, load_profiles, save_profiles

class Settings:
    def __init__(self):
        self.data = {}
    def value(self, key, default, type=str):
        return self.data.get(key, default)
    def setValue(self, key, value):
        self.data[key] = value

class ProjectProfilesTests(TestCase):
    def test_roundtrip_multiple_owners_and_account_isolation(self):
        settings = Settings()
        p = profile("yaVDR", ["seahawk1986/vdr", "SEAHawk1986/VDR"], ["yavdr"], ["team/ppa", "other/ppa"], "/tmp/logo.png")
        save_profiles(settings, "me", [p])
        self.assertEqual(load_profiles(settings, "ME"), (p,))
        self.assertEqual(load_profiles(settings, "other"), ())
        self.assertEqual(p.repositories, ("seahawk1986/vdr",))

    def test_invalid_resources(self):
        for value in ("https://github.com/x/y", "x/y?token=secret", "x/.."):
            with self.assertRaises(ValueError):
                profile("test", [value])

    def test_removal_is_local(self):
        settings = Settings()
        save_profiles(settings, "me", [profile("project")])
        save_profiles(settings, "me", [])
        self.assertEqual(load_profiles(settings, "me"), ())

    def test_owner_group(self):
        p = profile("yaVDR", ["seahawk1986/*", "seahawk1986/vdr"])
        self.assertEqual(p.repositories, ("seahawk1986/*", "seahawk1986/vdr"))

    def test_selected_project_and_order_persist_per_account(self):
        from launchpad_desktop.project_profiles import selected_profile, save_selection, move_profile
        settings = Settings()
        a, b = profile("A"), profile("B")
        values = move_profile((a, b), b, -1)
        self.assertEqual(values, (b, a))
        save_profiles(settings, "me", values)
        save_selection(settings, "me", b)
        self.assertEqual(selected_profile(settings, "me", load_profiles(settings, "me")), b)
        self.assertIsNone(selected_profile(settings, "other", values))
        save_selection(settings, "me", None)
        self.assertIsNone(selected_profile(settings, "me", values))


    def test_resource_shortcuts_are_explicit_and_never_choose_between_multiple_targets(self):
        from launchpad_desktop.project_profiles import resource_entries, single_navigation_resource
        p = profile("yaVDR", ["seahawk1986/*"], ["yavdr"], ["other/ppa"])
        self.assertEqual(resource_entries(p)[0], ("GitHub · seahawk1986/*", "github_owner", "seahawk1986"))
        self.assertEqual(single_navigation_resource(p, 7), ("github_owner", "seahawk1986"))
        self.assertEqual(single_navigation_resource(p, 6), ("project", "yavdr"))
        self.assertEqual(single_navigation_resource(p, 0), ("ppa", "other/ppa"))
        self.assertIsNone(single_navigation_resource(p, 1))
        self.assertIsNone(single_navigation_resource(profile("multi", ["owner/a", "owner/b"]), 7))


    def test_owner_workspace_separates_provider_names_and_remembers_team(self):
        from launchpad_desktop.project_profiles import owner_workspace, load_owner_workspace, save_owner_workspace
        settings = Settings()
        team = owner_workspace("Team", "GitHub-Team", "lp-team", True)
        save_owner_workspace(settings, "alice", team)
        self.assertEqual(load_owner_workspace(settings, "ALICE"), team)
        self.assertFalse(load_owner_workspace(settings, "other").team)
        personal = owner_workspace(team.name, team.github, team.launchpad, False)
        save_owner_workspace(settings, "alice", personal)
        self.assertEqual(load_owner_workspace(settings, "alice"), personal)
        self.assertEqual(personal.github, "github-team")
        with self.assertRaises(ValueError):
            owner_workspace("invalid", "https://example.test", "", True)


class ProjectRepositoryReadTests(TestCase):
    def test_exact_members_not_account_page(self):
        from threading import Event
        from unittest.mock import patch
        from launchpad_desktop.git_discovery import project_repositories
        from launchpad_desktop.launchpad import DetailPage, DetailRow
        event = Event()
        def read(owner, offset, cancelled, authenticated=False, exact_name=""):
            return DetailPage(owner, ("Repository",), (DetailRow((owner + "/" + exact_name,), github_name=owner + "/" + exact_name),), 0, False)
        with patch("launchpad_desktop.git_discovery.github_repositories", side_effect=read) as mock:
            page = project_repositories("alice", ("Alice/core", "alice/plugin", "ALICE/core"), 0, event, True, "VDR")
        self.assertEqual([r.github_name for r in page.rows], ["alice/core", "alice/plugin"])
        self.assertEqual(mock.call_count, 2)
        self.assertFalse(page.has_next)
        self.assertEqual(page.title, "VDR · GitHub")

    def test_inventory_reads_all_metadata_pages(self):
        from threading import Event
        from unittest.mock import patch
        from launchpad_desktop.git_discovery import repository_inventory, PAGE_SIZE
        from launchpad_desktop.launchpad import DetailPage, DetailRow
        pages = [DetailPage("A", ("Repository",), (DetailRow(("alice/one",), github_name="alice/one"),), 0, True),
                 DetailPage("B", ("Repository",), (DetailRow(("alice/two",), github_name="alice/two"),), PAGE_SIZE, False)]
        with patch("launchpad_desktop.git_discovery.github_repositories", side_effect=pages):
            page = repository_inventory("alice", Event(), authenticated=True)
        self.assertEqual([r.github_name for r in page.rows], ["alice/one", "alice/two"])
        self.assertFalse(page.has_next)

    def test_confirmed_mapping_requires_reviewed_target(self):
        from types import SimpleNamespace
        from launchpad_desktop.repository_preferences import remember_review_association, read_association
        settings = Settings()
        link = "https://api.launchpad.net/devel/~alice/+git/core"
        identity = ("alice", "alice", "alice/core")
        review = SimpleNamespace(page=SimpleNamespace(repository_link=link, rows=()))
        self.assertFalse(remember_review_association(settings, identity, review))
        target = SimpleNamespace(repository=link, github="alice/core", import_link="verified")
        review.page.rows = (SimpleNamespace(reviewed=target),)
        self.assertTrue(remember_review_association(settings, identity, review))
        self.assertEqual(read_association(settings, identity), link)
        self.assertEqual(read_association(settings, ("bob", "alice", "alice/core")), "")

    def test_project_recipe_selection_roundtrip(self):
        settings = Settings()
        link = "https://api.launchpad.net/devel/~alice/+recipe/core"
        p = profile("VDR", ["alice/core"], ppas=["alice/daily"], recipes=[link, link])
        save_profiles(settings, "alice", [p])
        self.assertEqual(load_profiles(settings, "alice")[0].recipes, (link,))
        self.assertEqual(load_profiles(settings, "bob"), ())
        with self.assertRaises(ValueError):
            profile("VDR", recipes=["https://other.invalid/~alice/+recipe/core"])


class PackageExpectationTests(TestCase):
    def test_repository_target_edit_preserves_other_project_rules(self):
        from launchpad_desktop.project_profiles import (PackageExpectation, save_package_expectations, load_package_expectations,
            repository_policy_projects, save_repository_expectations, planned_ppa_targets)
        settings = Settings()
        project = profile("Test", ["alice/core", "alice/tv"])
        wildcard = profile("Group", ["alice/*"])
        save_profiles(settings, "alice", (project, wildcard))
        keep = PackageExpectation("alice/tv", "github_only")
        old = PackageExpectation("alice/core", "package", "old", "alice/daily", "noble", "main")
        save_package_expectations(settings, "alice", project, (old, keep))
        self.assertEqual(repository_policy_projects(settings, "alice", "ALICE/core"), (project,))
        new = PackageExpectation("alice/core", "package", "new", "alice/stable", "resolute", "stable")
        self.assertEqual(save_repository_expectations(settings, "alice", project.id, "alice/core", (new,)), (keep, new))
        self.assertEqual(planned_ppa_targets(settings, "alice", "alice/stable"), (("Test", new),))
        with self.assertRaises(ValueError):
            save_repository_expectations(settings, "alice", project.id, "alice/core", (keep,))
        with self.assertRaises(ValueError):
            save_repository_expectations(settings, "bob", project.id, "alice/core", (new,))
        self.assertEqual(load_package_expectations(settings, "alice", project), (keep, new))
        self.assertEqual(save_repository_expectations(settings, "alice", project.id, "alice/core", ()), (keep,))

    def test_local_policy_roundtrip_and_scope(self):
        from launchpad_desktop.project_profiles import PackageExpectation, save_package_expectations, load_package_expectations
        settings = Settings()
        project = profile("Test", ["alice/core", "alice/tv"])
        rules = (PackageExpectation("alice/core", "package", "core-daily", "alice/daily", "noble", "main"),
                 PackageExpectation("alice/tv", "github_only"))
        self.assertEqual(save_package_expectations(settings, "alice", project, rules), rules)
        self.assertEqual(load_package_expectations(settings, "ALICE", project), rules)
        self.assertEqual(load_package_expectations(settings, "bob", project), ())
        self.assertEqual(load_package_expectations(settings, "alice", profile("Other", project.repositories)), ())
        with self.assertRaises(ValueError):
            save_package_expectations(settings, "alice", project, (*rules, PackageExpectation("alice/core", "github_only")))
