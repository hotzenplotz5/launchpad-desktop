"""CI-only: use the actual private artifact download and validation path."""
from datetime import datetime, timezone
import json
import os
from pathlib import Path
from threading import Event
from unittest.mock import patch

from launchpad_desktop import update_download
from launchpad_desktop.updates import ROOT, WORKFLOW_ID, candidates, version_key
from launchpad_desktop.git_discovery import _github_get


def main():
    token = os.environ["GH_TOKEN"]
    current = os.environ["EXPECTED_VERSION"]
    directory = Path(os.environ["RUNNER_TEMP"])
    cancel = Event()
    listing, _ = _github_get(ROOT + "/actions/artifacts", cancel, {"per_page": 100}, token)
    for candidate in candidates(listing["artifacts"], "0.0.0", datetime.now(timezone.utc)):
        if version_key(candidate.version) >= version_key(current):
            continue
        run, _ = _github_get(ROOT + f"/actions/runs/{candidate.run_id}", cancel, token=token)
        if (run.get("workflow_id") != WORKFLOW_ID or run.get("status") != "completed"
                or run.get("conclusion") != "success"):
            continue
        print(f"Downloading baseline {candidate.version}, run {candidate.run_id}", flush=True)
        # Only the credential source differs on CI; HTTP and verification are real.
        with patch.object(update_download, "_github_token", return_value=token):
            installer = update_download.download_update("ci", "0.0.0", candidate, cancel,
                                                       directory / "lpd-upgrade-download")
        (directory / "lpd-upgrade-baseline.json").write_text(
            json.dumps({"version": installer.version, "path": str(installer.path)}), encoding="utf-8")
        print(f"Verified baseline {installer.version}, run {candidate.run_id}, head {candidate.head}")
        return
    raise RuntimeError("No previous eligible installer available")


if __name__ == "__main__":
    main()
