"""Historical repair evidence remains advisory, scoped and publication based."""
from dataclasses import replace
from unittest import TestCase
from unittest.mock import Mock
import json

from launchpad_desktop.launchpad import LogPreview, BuildLogFinding
from launchpad_desktop.package_refresh import PackagingRepair, PackagingRepairRow, RepairExistingSourceRow, RepairReceipt, RepairSourceRow
from launchpad_desktop.repair_tracking import (
    failure_signature, stamp_repair_evidence, known_repair_matches,
    encode_receipt, decode_receipt, tracking_scope, record_tracking, load_tracking,
)


class RepairKnowledgeTests(TestCase):
    def setUp(self):
        self.target = PackagingRepair("owner/demo", "main", "a"*40, "a"*40,
            "private preimage", "private postimage", "same reviewed diff", "id",
            "repo", "recipe", "owner", "recipe text", "import", "ppa", "noble")
        self.preview = LogPreview("private log", False, (),
            (BuildLogFinding("build_depends", ((7, "Missing build dependency: libdemo-dev"),)),))
        self.row = self.stamp(self.target)
        self.receipt = decode_receipt(encode_receipt(RepairReceipt(self.row.reviewed, "b"*40)))

    def stamp(self, repair, *, preview=None, architecture="amd64", cls=PackagingRepairRow):
        return stamp_repair_evidence((cls(("Candidate", "", ""), reviewed=repair),),
            preview or self.preview, "binary", architecture, "build-link")[0]

    def test_signature_ignores_line_number_not_error_or_path(self):
        same = replace(self.preview, findings=(BuildLogFinding("build_depends",
            ((42, "Missing  build dependency: libdemo-dev"),)),))
        self.assertEqual(failure_signature(same), failure_signature(self.preview))
        other = replace(self.preview, findings=(BuildLogFinding("build_depends",
            ((7, "Missing build dependency: libother-dev"),)),))
        self.assertNotEqual(failure_signature(other), failure_signature(self.preview))
        self.assertEqual(failure_signature(LogPreview("unknown", False)), "")
        self.assertNotEqual(failure_signature(LogPreview("", False, ("a",))),
                            failure_signature(LogPreview("", False, ("b",))))

    def test_published_receipt_matches_current_reverified_fix_only(self):
        records = ((self.receipt, "published", ""),)
        current = self.stamp(replace(self.target, base_sha="c"*40, head="c"*40))
        self.assertEqual(known_repair_matches((current,), records), ((current, self.receipt),))
        for phase in ("waiting", "failed", "paused", "stopped"):
            self.assertEqual(known_repair_matches((current,), ((self.receipt, phase, ""),)), ())
        for changed in (replace(self.target, archive="other"), replace(self.target, series="resolute"),
                        replace(self.target, diff="conflicting diff"), replace(self.target, repo_id="other"),
                        replace(self.target, recipe_text="changed"), replace(self.target, branch="stable")):
            self.assertEqual(known_repair_matches((self.stamp(changed),), records), ())
        self.assertEqual(known_repair_matches((self.stamp(self.target, architecture="arm64"),), records), ())
        source = RepairSourceRow(("Observed", "", ""), target=self.row.reviewed)
        self.assertEqual(known_repair_matches((source,), records), ())

    def test_existing_source_requires_same_published_commit(self):
        records = ((self.receipt, "published", ""),)
        candidate = replace(self.target, head=self.receipt.commit, diff="")
        existing = self.stamp(candidate, cls=RepairExistingSourceRow)
        self.assertEqual(known_repair_matches((existing,), records), ((existing, self.receipt),))
        other = self.stamp(replace(candidate, head="d"*40), cls=RepairExistingSourceRow)
        self.assertEqual(known_repair_matches((other,), records), ())

    def test_roundtrip_preserves_provenance_without_patch_or_write_authority(self):
        encoded = encode_receipt(RepairReceipt(replace(self.row.reviewed, auto_followup=True), "b"*40))
        raw = json.dumps(encoded)
        for secret in ("private log", "private preimage", "private postimage", "same reviewed diff",
                       "Missing build dependency"):
            self.assertNotIn(secret, raw)
        self.assertEqual(self.receipt.repair.diff, "")
        self.assertFalse(self.receipt.repair.auto_followup)
        self.assertTrue(self.receipt.repair.fix_digest)
        self.assertEqual(self.receipt.repair.failure_build, "build-link")
        for field in ("failure_signature", "failure_kind", "failure_architecture", "failure_build", "fix_digest"):
            encoded["repair"].pop(field)
        old = decode_receipt(encoded)
        self.assertEqual(known_repair_matches((self.row,), ((old, "published", ""),)), ())

    def test_journal_scope_and_status_only_read_keep_evidence(self):
        settings = Mock()
        stored = {}
        settings.value.side_effect = lambda key, default="", **kw: stored.get(key, default)
        settings.setValue.side_effect = lambda key, value: stored.__setitem__(key, value)
        scope = tracking_scope("alice", "actor")
        record_tracking(settings, scope, self.receipt, "published", create=True)
        self.assertEqual(load_tracking(settings, tracking_scope("bob", "actor")), [])
        self.assertEqual(load_tracking(settings, tracking_scope("alice", "other")), [])
        no_evidence = replace(self.receipt, repair=replace(self.receipt.repair,
            failure_signature="", failure_kind="", failure_architecture="", failure_build="", fix_digest=""))
        record_tracking(settings, scope, no_evidence, "published")
        records = load_tracking(settings, scope)
        self.assertEqual(records[0][0].repair.failure_signature, self.row.reviewed.failure_signature)
        self.assertEqual(known_repair_matches((self.row,), records)[0][1].commit, self.receipt.commit)

    def test_sync_job_links_only_exact_original_recipe_build(self):
        from launchpad_desktop.project_assistant import PackageSetupJob, PackageSetupProgress
        from launchpad_desktop.repair_tracking import sync_job_repair
        p = replace(self.receipt.repair, failure_kind="recipe")
        receipt = replace(self.receipt, repair=p)
        job = PackageSetupJob(p.repository, p.branch, p.archive,
            PackageSetupProgress("sync", "complete", "", ()),
            sync_recipe=p.recipe, sync_build=p.failure_build, sync_series=p.series,
            sync_imports=((p.lp_repository, p.repository, p.branch, p.base_sha, p.import_link),),
            sync_text=p.recipe_text)
        record = (receipt, "waiting", "")
        self.assertEqual(sync_job_repair(job, (record,), "owner"), record)
        self.assertEqual(sync_job_repair(job, ((receipt, "published", ""),), "owner")[1], "published")
        for changed in (replace(job, sync_build="other"), replace(job, sync_series="other"),
                        replace(job, sync_text="other"), replace(job, archive="other"),
                        replace(job, sync_imports=((p.lp_repository, p.repository, p.branch, "c"*40, p.import_link),))):
            self.assertIsNone(sync_job_repair(changed, (record,), "owner"))
        self.assertIsNone(sync_job_repair(job, (record,), "other"))
        self.assertIsNone(sync_job_repair(job, (record, (replace(receipt, commit="c"*40), "waiting", "")), "owner"))

    def test_sync_job_follows_only_observed_successor_after_restart(self):
        from types import SimpleNamespace
        from launchpad_desktop.project_assistant import PackageSetupJob, PackageSetupProgress
        from launchpad_desktop.repair_tracking import sync_job_repair, observation_signature
        p = replace(self.receipt.repair, failure_kind="recipe")
        first = replace(self.receipt, repair=p)
        job = PackageSetupJob(p.repository, p.branch, p.archive,
            PackageSetupProgress("sync", "complete", "", ()),
            sync_recipe=p.recipe, sync_build=p.failure_build, sync_series=p.series,
            sync_imports=((p.lp_repository, p.repository, p.branch, p.base_sha, p.import_link),),
            sync_text=p.recipe_text)
        second = RepairReceipt(replace(p, base_sha=first.commit, head=first.commit,
            failure_build="next-build", attempt=2), "c"*40)
        page = SimpleNamespace(phase="failed", new_failures=(SimpleNamespace(kind="recipe", link="next-build"),))
        evidence = observation_signature(first, page)
        old = (first, "failed", evidence)
        new = (second, "waiting", "")
        self.assertEqual(sync_job_repair(job, (old, new), "owner"), new)
        self.assertEqual(sync_job_repair(job, ((first, "failed", ""), new), "owner")[0], first)
        wrong = (replace(second, repair=replace(second.repair, base_sha="d"*40)), "waiting", "")
        self.assertEqual(sync_job_repair(job, (old, wrong), "owner"), old)
        ambiguous = (replace(second, commit="d"*40), "waiting", "")
        self.assertEqual(sync_job_repair(job, (old, new, ambiguous), "owner"), old)
        settings = Mock()
        stored = {}
        settings.value.side_effect = lambda key, default="", **kw: stored.get(key, default)
        settings.setValue.side_effect = lambda key, value: stored.__setitem__(key, value)
        scope = tracking_scope("owner", "actor")
        record_tracking(settings, scope, first, "failed", evidence, create=True)
        record_tracking(settings, scope, first, "stopped", json.dumps([[], "HEAD changed"]))
        record_tracking(settings, scope, second, "waiting", "", create=True)
        self.assertEqual(sync_job_repair(job, load_tracking(settings, scope), "owner")[0].commit, second.commit)


    def test_durable_repair_restarts_with_exact_actor_and_never_replays_claim(self):
        from pathlib import Path
        from tempfile import TemporaryDirectory
        from threading import Event
        from types import SimpleNamespace
        from unittest.mock import patch
        from launchpad_desktop.cache import Cache
        from launchpad_desktop.launchpad import WriteUnconfirmed
        from launchpad_desktop.package_refresh import RepairFollowupRow
        from launchpad_desktop.project_assistant import poll_package_setups
        from launchpad_desktop.repair_tracking import start_durable_repair
        receipt = self.receipt
        imported = SimpleNamespace(imported_sha=receipt.commit, repository="repo",
                                   build_receipt=(), state="build_available")
        pending = SimpleNamespace(imported_sha="a"*40, repository="repo",
                                  build_receipt=(), state="import_available")
        def page(target, phase="waiting", rows=True):
            return SimpleNamespace(phase=phase, observed_target=target,
                rows=(RepairFollowupRow(("target", "", ""), receipt=receipt, reviewed=target),) if rows else ())
        built = SimpleNamespace(imported_sha=receipt.commit, repository="repo",
            build_receipt=("accepted", "build", "Needs building", ""), source_publication_link="publication")
        with TemporaryDirectory() as tmp:
            path = Path(tmp) / "cache.sqlite"
            cache = Cache(path)
            with patch("launchpad_desktop.package_refresh.repair_followup_page", return_value=page(pending)) as read, \
                 patch("launchpad_desktop.package_refresh.advance_repair_followup", side_effect=WriteUnconfirmed()) as dispatch, \
                 patch("launchpad_desktop.package_refresh.package_github_reads"), \
                 patch("launchpad_desktop.repair_tracking.observation_signature", return_value="[]"):
                first = start_durable_repair("owner", "actor", receipt, cache, Event())
                self.assertEqual(first.state, "unconfirmed")
                self.assertEqual(dispatch.call_count, 1)
                cache = Cache(path)
                count = read.call_count
                self.assertEqual(poll_package_setups("other", cache, Event(), actor="actor", now=10**12), ())
                poll_package_setups("owner", cache, Event(), actor="other", now=10**12)
                poll_package_setups("owner", cache, Event(), actor="actor", authorized=False, now=10**12)
                self.assertEqual(read.call_count, count)
                poll_package_setups("owner", cache, Event(), actor="actor", now=10**12)
                self.assertEqual(dispatch.call_count, 1)
                read.return_value = page(imported)
                dispatch.side_effect = None
                dispatch.return_value = "Build requested"
                poll_package_setups("owner", cache, Event(), actor="actor", now=10**12+1000)
                self.assertEqual(dispatch.call_count, 2)
                poll_package_setups("owner", cache, Event(), actor="actor", now=10**12+2000)
                self.assertEqual(dispatch.call_count, 2)
                read.return_value = page(built, "published", rows=False)
                done = poll_package_setups("owner", cache, Event(), actor="actor", now=10**12+3000)[0]
                self.assertEqual(done.progress.state, "complete")
                self.assertEqual(done.repair_receipt.commit, receipt.commit)
                self.assertEqual(done.progress.steps[-1], ("repair-publication", "observed", "publication"))
                self.assertEqual(dispatch.call_count, 2)


    def test_initial_confirmed_commit_persists_without_remote_dispatch(self):
        from pathlib import Path
        from tempfile import TemporaryDirectory
        from threading import Event
        from unittest.mock import patch
        from launchpad_desktop.cache import Cache
        from launchpad_desktop.repair_tracking import register_durable_repair
        from launchpad_desktop.project_assistant import package_setup_jobs
        with TemporaryDirectory() as tmp:
            path = Path(tmp) / "cache.sqlite"
            with patch("launchpad_desktop.package_refresh.advance_repair_followup") as dispatch:
                first = register_durable_repair("owner", "actor", self.receipt, Cache(path), Event())
                second = register_durable_repair("owner", "actor", self.receipt, Cache(path), Event())
                self.assertEqual(first, second)
                jobs = package_setup_jobs("owner", Cache(path))
                self.assertEqual(len(jobs), 1)
                self.assertEqual(jobs[0].repair_receipt.commit, self.receipt.commit)
                self.assertEqual(jobs[0].repair_actor, "actor")
                self.assertEqual(jobs[0].repair_phase, "waiting")
                self.assertFalse(jobs[0].repair_receipt.repair.auto_followup)
                dispatch.assert_not_called()


    def test_durable_recipe_update_uncertain_readback_without_replay(self):
        from pathlib import Path
        from tempfile import TemporaryDirectory
        from threading import Event
        from types import SimpleNamespace
        from unittest.mock import patch
        from launchpad_desktop.cache import Cache
        from launchpad_desktop.launchpad import WriteUnconfirmed
        from launchpad_desktop.package_refresh import RecipeBranchUpdate
        from launchpad_desktop.project_assistant import poll_package_setups
        from launchpad_desktop.repair_tracking import register_durable_repair
        p = self.receipt.repair
        old_text = "lp:~owner/demo/+git/demo old\n"
        new_text = old_text.replace(" old", " main")
        update = RecipeBranchUpdate("old", "a"*40, old_text, (p.series,), True, "1", "c"*40)
        receipt = RepairReceipt(replace(p, head=self.receipt.commit, recipe_text=new_text,
                                       recipe_update=update, auto_followup=True), self.receipt.commit)
        with TemporaryDirectory() as tmp:
            path = Path(tmp) / "cache.sqlite"
            cache = Cache(path)
            register_durable_repair("owner", "actor", receipt, cache, Event())
            with patch("launchpad_desktop.package_refresh.observe_recipe_branch_update", return_value="previous") as observe, \
                 patch("launchpad_desktop.package_refresh.apply_recipe_branch_update", side_effect=WriteUnconfirmed()) as write, \
                 patch("launchpad_desktop.package_refresh.repair_followup_page") as follow, \
                 patch("launchpad_desktop.package_refresh.package_github_reads"), \
                 patch("launchpad_desktop.repair_tracking.observation_signature", return_value="[]"):
                jobs = poll_package_setups("owner", cache, Event(), actor="actor", now=10**12)
                self.assertEqual(jobs[0].progress.steps[0][1], "unconfirmed")
                write.assert_called_once()
                follow.assert_not_called()
                cache = Cache(path)
                poll_package_setups("owner", cache, Event(), actor="actor", now=10**12+1000)
                write.assert_called_once()
                follow.assert_not_called()
                observe.return_value = "observed"
                follow.return_value = SimpleNamespace(phase="waiting", observed_target=None, rows=())
                jobs = poll_package_setups("owner", cache, Event(), actor="actor", now=10**12+2000)
                write.assert_called_once()
                follow.assert_called_once()
                self.assertEqual(jobs[0].progress.steps[0], ("repair-recipe", "observed", p.recipe))


    def test_sync_lineage_follows_exact_reviewed_branch_transition(self):
        from launchpad_desktop.package_refresh import RecipeBranchUpdate
        from launchpad_desktop.project_assistant import PackageSetupJob, PackageSetupProgress
        from launchpad_desktop.repair_tracking import sync_job_repair
        p = replace(self.receipt.repair, failure_kind="recipe",
                    branch="old", recipe_text="lp:~owner/demo/+git/demo old\n")
        job = PackageSetupJob(p.repository, p.branch, p.archive,
            PackageSetupProgress("sync", "complete", "", ()),
            sync_recipe=p.recipe, sync_build=p.failure_build, sync_series=p.series,
            sync_imports=((p.lp_repository, p.repository, p.branch, p.base_sha, p.import_link),),
            sync_text=p.recipe_text)
        update = RecipeBranchUpdate(p.branch, p.base_sha, p.recipe_text, (p.series,),
                                    True, "1", "c"*40, "c"*40)
        text = p.recipe_text.replace(" old", " main")
        first = RepairReceipt(replace(p, branch="main", head="b"*40,
                              recipe_text=text, recipe_update=update), "b"*40)
        evidence = json.dumps([[], "failed", [["recipe", "next-build"]]])
        old = (first, "failed", evidence)
        second = RepairReceipt(replace(first.repair, base_sha=first.commit, head=first.commit,
                               recipe_update=None, failure_build="next-build", attempt=2), "d"*40)
        next_record = (second, "waiting", "")
        self.assertEqual(sync_job_repair(job, (old, next_record), "owner"), next_record)
        wrong = replace(first, repair=replace(first.repair,
                        recipe_update=replace(update, previous_head="e"*40)))
        self.assertIsNone(sync_job_repair(job, ((wrong, "failed", evidence), next_record), "owner"))
        wrong_text = replace(second, repair=replace(second.repair, recipe_text=p.recipe_text))
        self.assertEqual(sync_job_repair(job, (old, (wrong_text, "waiting", "")), "owner"), old)
        wrong_branch = replace(second, repair=replace(second.repair, branch="old"))
        self.assertEqual(sync_job_repair(job, (old, (wrong_branch, "waiting", "")), "owner"), old)
