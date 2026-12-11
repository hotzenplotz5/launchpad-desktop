"""Read-only public package diagnosis using the production comparison owner."""
import argparse
import json
import os
import re
from threading import Event
from tempfile import TemporaryDirectory
from time import monotonic

from launchpad_desktop.application import error_summary
from launchpad_desktop.launchpad import configure_public_cache, public_session
from launchpad_desktop.package_overview import read_recipe_inventory
from launchpad_desktop.package_refresh import compare_team_recipe, RefreshRow


def public_binary_control_probe(cancel):
    """Independent known public provider, not a fixture or a build request."""
    from launchpad_desktop.publication_chain import read_published_binary_control
    from launchpad_desktop.preflight import control_paragraphs, _provides_field
    archive_link = "https://api.launchpad.net/devel/ubuntu/+archive/primary"
    arch_link = "https://api.launchpad.net/devel/ubuntu/noble/amd64"
    phase = "archive"
    try:
        deadline = monotonic() + 25
        archive = public_session().distributions["ubuntu"].main_archive
        if archive.self_link != archive_link or archive.private is not False:
            raise ValueError("archive identity")
        phase = "publication"
        records = archive.getPublishedBinaries(binary_name="debconf", exact_match=True,
            status="Published", distro_arch_series=arch_link, pocket="Release")[:3]
        record = next((b for b in records if b.archive_link == archive_link
                       and b.distro_arch_series_link == arch_link and b.status == "Published"
                       and b.binary_package_name == "debconf" and b.pocket == "Release"
                       and b.architecture_specific is False
                       and b.self_link.startswith(archive_link + "/+binarypub/")
                       and b.self_link.removeprefix(archive_link + "/+binarypub/").isdigit()), None)
        if record is None:
            print("LIVE_BINARY_CONTROL=NOT_VERIFIED phase=publication reason=no exact public debconf record", flush=True)
            return
        phase = "file metadata / download / control"
        raw, digest = read_published_binary_control(record, cancel, deadline)
        phase = "identity / Provides"
        stanzas = control_paragraphs(raw)
        if len(stanzas) != 1:
            raise ValueError("ambiguous control")
        stanza = stanzas[0]
        if (stanza.get("package") != "debconf" or stanza.get("version") != record.binary_package_version
                or stanza.get("architecture") != "all" or not any(name == "debconf-2.0"
                for name, _ in _provides_field(stanza.get("provides", "")))):
            raise ValueError("control identity or expected virtual provider differs")
        print("LIVE_BINARY_CONTROL=PASS " + json.dumps({"publication": record.self_link,
              "version": record.binary_package_version, "publication_arch": arch_link,
              "binary_arch": stanza["architecture"], "provides": stanza["provides"],
              "multi_arch": stanza.get("multi-arch", ""), "sha256": digest}), flush=True)
    except Exception as exc:
        # Keep public probe outcome separate from the existing inventory exit code.
        reason = error_summary(exc)
        if type(exc) is ValueError and str(exc).startswith(("Binary ", "Invalid ", "Unsupported ", "Missing ",
                "Zstandard ", "Incomplete ", "Oversized ", "Truncated ", "Ambiguous ", "Unexpected ")):
            reason += ": " + str(exc)
        print("LIVE_BINARY_CONTROL=NOT_VERIFIED phase=" + phase + " reason=" + reason, flush=True)


def public_ci_getter(token):
    """Use a CI read token only for confirmed public GitHub repositories.

    The production GitHub transport remains the only HTTP implementation.
    No token from CI is stored in the user's credential store or app settings.
    """
    from launchpad_desktop.git_discovery import _github_get
    allowed = set()

    def get(path, cancelled):
        match = re.fullmatch(r"(/repos/[^/?#]+/[^/?#]+)(/[^?#]*)?", path)
        if not match:
            raise ValueError("Non-repository diagnostic read")
        base, suffix = match.groups()
        if suffix and base not in allowed:
            raise ValueError("Public repository not confirmed")
        data, more = _github_get(path, cancelled, token=token)
        if not suffix:
            if data.get("private") is not False:
                allowed.discard(base)
                raise ValueError("Public repository not confirmed")
            allowed.add(base)
        return data, more
    return get


def observed_preflight_probe(targets, cancel):
    from launchpad_desktop.preflight import run_preflight, project_dependency_graph
    if not targets:
        print("LIVE_PREFLIGHT=NOT_VERIFIED reason=no confirmed public recipe target", flush=True)
        return
    try:
        token = os.environ.get("LPD_DIAGNOSTIC_GITHUB_TOKEN", "")
        reports, skipped = run_preflight(tuple(targets[:2]), cancel,
                                         **({"getter": public_ci_getter(token)} if token else {}))
        graph = project_dependency_graph(reports)
        verified = sum(r.control_verified for r in reports)
        print("LIVE_PREFLIGHT=" + ("PASS" if verified else "NOT_VERIFIED") + " " + json.dumps({
            "scope": "public read only, pinned control identity; not APT/build acceptance",
            "reports": len(reports), "verified_controls": verified,
            "omitted_targets": skipped + max(0, len(targets)-2),
            "edges": len(graph.edges), "unresolved": len(graph.unresolved)}), flush=True)
        for report in reports:
            print("LIVE_PREFLIGHT_TARGET=" + json.dumps({"recipe": report.target.recipe,
                "archive": report.target.archive, "series": report.target.series,
                "revision": report.target.github_sha, "control_verified": report.control_verified,
                "checks": report.checks}, ensure_ascii=True), flush=True)
    except Exception as exc:
        print("LIVE_PREFLIGHT=NOT_VERIFIED reason=" + error_summary(exc), flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--account", required=True)
    parser.add_argument("--limit", type=int, default=10)
    parser.add_argument("--preflight", action="store_true", help="Run bounded public binary and recipe probes")
    args = parser.parse_args()
    if not re.fullmatch(r"[a-z0-9][a-z0-9.+-]*", args.account) or not 1 <= args.limit <= 20:
        parser.error("Expected public Launchpad account and 1–20 recipes")
    cancel = Event()
    observed = 0
    preflight_done = False
    with TemporaryDirectory(prefix="lpd-live-") as directory:
        configure_public_cache(directory)
        if args.preflight:
            public_binary_control_probe(cancel)
        try:
            page = read_recipe_inventory(args.account, None, cancel, max_pages=2)
        except Exception as exc:
            print("LIVE_INVENTORY=FAIL " + error_summary(exc), flush=True)
            return 1
        print("LIVE_INVENTORY=PASS count=" + str(len(page.rows)) +
              " partial=" + str(page.has_next or len(page.rows) > args.limit), flush=True)
        for row in page.rows[:args.limit]:
            print("RECIPE=" + json.dumps({"name": row.cells[0], "recipe": row.recipe_link,
                                         "archive": row.archive_link}, ensure_ascii=True), flush=True)
            try:
                review = compare_team_recipe(args.account, row.recipe_link, cancel)
                targets = [r.reviewed for r in review.page.rows if isinstance(r, RefreshRow) and r.reviewed]
                print("REVIEW=" + json.dumps({"state": review.state, "checked": review.checked_at,
                                             "targets": len(targets)}, ensure_ascii=True), flush=True)
                for t in targets:
                    observed += 1
                    print("TARGET=" + json.dumps({"github": t.github, "branch": t.branch,
                        "archive": t.archive, "series": t.series, "github_sha": t.github_sha,
                        "imported_sha": t.imported_sha, "built_sha": t.built_sha,
                        "published_sha": t.published_sha, "published_version": t.published_version,
                        "state": t.state, "evidence": t.evidence}, ensure_ascii=True), flush=True)
                if not targets:
                    print("REVIEW_NO_TARGET=" + json.dumps(review.page.summary, ensure_ascii=True), flush=True)
                # Run the first eligible recipe preflight before later inventory
                # consumes the shared anonymous GitHub API quota.
                if args.preflight and not preflight_done:
                    candidates = tuple(dict.fromkeys(t for t in targets if t.github_sha
                                                     and t.recipe_check == "base_target_confirmed"))
                    if candidates:
                        preflight_done = True
                        observed_preflight_probe(candidates, cancel)
            except Exception as exc:
                print("REVIEW_ERROR=" + error_summary(exc), flush=True)
        print("LIVE_TARGETS_OBSERVED=" + str(observed), flush=True)
        if args.preflight and not preflight_done:
            observed_preflight_probe((), cancel)
    return 0 if observed else 1


if __name__ == "__main__":
    raise SystemExit(main())
