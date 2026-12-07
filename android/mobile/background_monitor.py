"""Headless Android scheduled job, reusing the public Launchpad adapter."""
import os
from pathlib import Path

from launchpad_desktop.launchpad import Cancelled, configure_public_cache, list_public_builds
from monitor_journal import MonitorJournal, poll_pages


def run_job(journal, bridge, reader=list_public_builds):
    request = journal.background_request()
    if not request or bridge.cancelled():
        return
    class CancelFlag:
        def is_set(self):
            return bool(bridge.cancelled())
    pages = poll_pages(request["targets"], reader, CancelFlag())
    if bridge.cancelled():
        return
    result = journal.observe(request["generation"], pages, foreground=False)
    if result and (result[2] or result[3]) and not bridge.cancelled():
        current = journal.background_request()
        if current and current["generation"] == request["generation"] and current["notifications"]:
            bridge.notify(result[0], result[1], current["german"])


def main():
    from jnius import autoclass
    bridge = autoclass("org.kivy.android.LpdMonitorJob")
    try:
        private = Path(os.environ["ANDROID_PRIVATE"])
        journal = MonitorJournal(private)
        if journal.background_request() and not bridge.cancelled():
            import httplib2
            from verified_https import android_system_ca_directory, install_verified_opener, verified_context
            ca = Path(__file__).resolve().with_name("ca-bundle.pem")
            os.environ["SSL_CERT_FILE"] = str(ca)
            context, _ = verified_context(ca, android_system_ca_directory())
            install_verified_opener(context)
            httplib2.CA_CERTS = str(ca)
            cache = private / "lpd-monitor-http"
            cache.mkdir(parents=True, exist_ok=True)
            configure_public_cache(cache)
            run_job(journal, bridge)
        print("LPD_AND_MONITOR_JOB_FINISHED", flush=True)
    except Cancelled:
        pass
    except Exception as exc:
        # Fixed class only; never output PPA, account or response bodies.
        print("LPD_AND_MONITOR_JOB_FAILED " + type(exc).__name__, flush=True)
    finally:
        bridge.finish()


if __name__ == "__main__":
    main()
