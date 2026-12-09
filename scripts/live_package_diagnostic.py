"""Read-only public package diagnosis using the production comparison owner."""
import argparse
import json
import re
from threading import Event
from tempfile import TemporaryDirectory

from launchpad_desktop.application import error_summary
from launchpad_desktop.launchpad import configure_public_cache
from launchpad_desktop.package_overview import read_recipe_inventory
from launchpad_desktop.package_refresh import compare_team_recipe, RefreshRow


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--account", required=True)
    parser.add_argument("--limit", type=int, default=10)
    args = parser.parse_args()
    if not re.fullmatch(r"[a-z0-9][a-z0-9.+-]*", args.account) or not 1 <= args.limit <= 20:
        parser.error("Expected public Launchpad account and 1–20 recipes")
    cancel = Event()
    observed = 0
    with TemporaryDirectory(prefix="lpd-live-") as directory:
        configure_public_cache(directory)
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
            except Exception as exc:
                print("REVIEW_ERROR=" + error_summary(exc), flush=True)
        print("LIVE_TARGETS_OBSERVED=" + str(observed), flush=True)
    return 0 if observed else 1


if __name__ == "__main__":
    raise SystemExit(main())
