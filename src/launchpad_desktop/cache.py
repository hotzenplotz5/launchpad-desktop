"""Complete, account-scoped snapshots of public PPA lists."""
import json
from hashlib import sha256
import sqlite3
from contextlib import closing
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path

from .launchpad import API_VERSION, Archive


@dataclass(frozen=True)
class Snapshot:
    archives: tuple[Archive, ...]
    fetched_at: str


class Cache:
    def __init__(self, path: Path):
        self.path = path

    def _connect(self):
        self.path.parent.mkdir(parents=True, exist_ok=True)
        conn = sqlite3.connect(self.path, timeout=5)
        try:
            conn.execute(
                "CREATE TABLE IF NOT EXISTS public_ppa_snapshot_v1 ("
                "account TEXT NOT NULL, api_version TEXT NOT NULL, "
                "fetched_at TEXT NOT NULL, payload TEXT NOT NULL, "
                "PRIMARY KEY(account, api_version))"
            )
            conn.execute(
                "CREATE TABLE IF NOT EXISTS copy_result_v1 ("
                "account TEXT NOT NULL, api_version TEXT NOT NULL, "
                "request_key TEXT NOT NULL, payload TEXT NOT NULL, "
                "PRIMARY KEY(account, api_version, request_key))"
            )
            conn.execute(
                "CREATE TABLE IF NOT EXISTS refresh_import_v1 ("
                "account TEXT NOT NULL, api_version TEXT NOT NULL, "
                "import_key TEXT NOT NULL, payload TEXT NOT NULL, "
                "PRIMARY KEY(account, api_version, import_key))"
            )
            conn.execute(
                "CREATE TABLE IF NOT EXISTS refresh_build_v1 ("
                "account TEXT NOT NULL, api_version TEXT NOT NULL, "
                "target_key TEXT NOT NULL, payload TEXT NOT NULL, "
                "PRIMARY KEY(account, api_version, target_key))"
            )
            conn.execute(
                "CREATE TABLE IF NOT EXISTS public_package_status_v1 ("
                "account TEXT NOT NULL, api_version TEXT NOT NULL, "
                "github TEXT NOT NULL, state TEXT NOT NULL, checked_at TEXT NOT NULL, "
                "pushed_at TEXT NOT NULL, PRIMARY KEY(account, api_version, github))"
            )
            conn.execute(
                "CREATE TABLE IF NOT EXISTS public_package_upload_rejection_v1 ("
                "account TEXT NOT NULL, api_version TEXT NOT NULL, github TEXT NOT NULL, "
                "PRIMARY KEY(account, api_version, github))"
            )
            conn.execute(
                "CREATE TABLE IF NOT EXISTS github_fork_scan_v1 ("
                "actor TEXT NOT NULL, repository TEXT NOT NULL, payload TEXT NOT NULL, "
                "PRIMARY KEY(actor, repository))"
            )
            conn.execute(
                "CREATE TABLE IF NOT EXISTS github_fork_watch_v1 ("
                "actor TEXT NOT NULL, repository TEXT NOT NULL, payload TEXT NOT NULL, "
                "PRIMARY KEY(actor, repository))"
            )
            conn.execute(
                "CREATE TABLE IF NOT EXISTS package_setup_v1 ("
                "account TEXT NOT NULL, api_version TEXT NOT NULL, "
                "job_id TEXT NOT NULL, payload TEXT NOT NULL, "
                "PRIMARY KEY(account, api_version, job_id))"
            )
        except Exception:
            conn.close()
            raise
        return conn

    def load(self, account: str) -> Snapshot | None:
        with closing(self._connect()) as conn:
            row = conn.execute(
                "SELECT fetched_at, payload FROM public_ppa_snapshot_v1 "
                "WHERE account = ? AND api_version = ?",
                (account, API_VERSION),
            ).fetchone()
        if row is None:
            return None
        return Snapshot(tuple(Archive(**item) for item in json.loads(row[1])), row[0])

    def save(self, account: str, archives: tuple[Archive, ...]) -> Snapshot:
        fetched = datetime.now(timezone.utc).isoformat(timespec="seconds")
        payload = json.dumps([asdict(archive) for archive in archives], ensure_ascii=False)
        with closing(self._connect()) as conn, conn:
            conn.execute(
                "INSERT INTO public_ppa_snapshot_v1 VALUES (?, ?, ?, ?) "
                "ON CONFLICT(account, api_version) DO UPDATE SET "
                "fetched_at=excluded.fetched_at, payload=excluded.payload",
                (account, API_VERSION, fetched, payload),
            )
        return Snapshot(archives, fetched)


    def save_copy(self, account, result):
        key = json.dumps(asdict(result.request), sort_keys=True, ensure_ascii=False)
        payload = json.dumps(asdict(result), ensure_ascii=False)
        with closing(self._connect()) as conn, conn:
            conn.execute(
                "INSERT INTO copy_result_v1 VALUES (?, ?, ?, ?) "
                "ON CONFLICT(account, api_version, request_key) DO UPDATE SET payload=excluded.payload",
                (account, API_VERSION, key, payload),
            )

    def load_copies(self, account):
        from .operations import CopyRequest, CopyResult

        with closing(self._connect()) as conn:
            rows = conn.execute(
                "SELECT payload FROM copy_result_v1 WHERE account = ? AND api_version = ?",
                (account, API_VERSION),
            ).fetchall()
        results = []
        for (payload,) in rows:
            value = json.loads(payload)
            value["request"] = CopyRequest(**value["request"])
            for name in ("expected_binaries", "missing_binaries", "observed_binaries"):
                value[name] = tuple(tuple(row) for row in value.get(name, ()))
            results.append(CopyResult(**value))
        return tuple(results)


    @staticmethod
    def _refresh_import_key(target):
        # One import can feed several recipes/series; never store recipe text
        # or credentials. A different source revision is a different receipt.
        values = (target.github.casefold(), target.repository, target.import_link, target.branch)
        return sha256(json.dumps(values).encode("utf-8")).hexdigest()

    def save_refresh_import(self, account, target, outcome):
        if outcome not in ("unconfirmed", "accepted", "running", "rejected", "observed"):
            raise ValueError("Invalid import receipt outcome")
        payload = json.dumps({"head": target.github_sha, "outcome": outcome,
                              "checked_at": datetime.now(timezone.utc).isoformat(timespec="seconds")})
        with closing(self._connect()) as conn, conn:
            conn.execute(
                "INSERT INTO refresh_import_v1 VALUES (?, ?, ?, ?) "
                "ON CONFLICT(account, api_version, import_key) DO UPDATE SET payload=excluded.payload",
                (account.casefold(), API_VERSION, self._refresh_import_key(target), payload),
            )

    def load_refresh_import(self, account, target):
        with closing(self._connect()) as conn:
            row = conn.execute(
                "SELECT payload FROM refresh_import_v1 WHERE account = ? AND api_version = ? AND import_key = ?",
                (account.casefold(), API_VERSION, self._refresh_import_key(target)),
            ).fetchone()
        if row is None:
            return None
        value = json.loads(row[0])
        if not isinstance(value, dict):
            raise ValueError("Invalid cached import receipt")
        if (value.get("head") != target.github_sha or
                value.get("outcome") not in ("unconfirmed", "accepted", "running")):
            return None
        if not isinstance(value.get("checked_at"), str):
            raise ValueError("Invalid cached import receipt timestamp")
        return value

    @staticmethod
    def _refresh_build_key(target):
        # Hash exact recipe text and target identity; do not persist recipe text.
        return sha256(json.dumps(target.identity).encode("utf-8")).hexdigest()

    def save_refresh_build(self, account, target, outcome, link="", state=""):
        if outcome not in ("unconfirmed", "accepted", "rejected"):
            raise ValueError("Invalid build receipt outcome")
        payload = json.dumps({"outcome": outcome, "link": link, "state": state,
                              "checked_at": datetime.now(timezone.utc).isoformat(timespec="seconds")})
        with closing(self._connect()) as conn, conn:
            conn.execute(
                "INSERT INTO refresh_build_v1 VALUES (?, ?, ?, ?) "
                "ON CONFLICT(account, api_version, target_key) DO UPDATE SET payload=excluded.payload",
                (account.casefold(), API_VERSION, self._refresh_build_key(target), payload))

    def load_refresh_build(self, account, target):
        with closing(self._connect()) as conn:
            row = conn.execute(
                "SELECT payload FROM refresh_build_v1 WHERE account = ? AND api_version = ? AND target_key = ?",
                (account.casefold(), API_VERSION, self._refresh_build_key(target))).fetchone()
        if row is None:
            return None
        value = json.loads(row[0])
        if (not isinstance(value, dict) or value.get("outcome") not in ("unconfirmed", "accepted", "rejected")
                or not all(isinstance(value.get(k), str) for k in ("link", "state", "checked_at"))):
            raise ValueError("Invalid cached build receipt")
        return value

    def save_package_status(self, account, github, state, checked_at, pushed_at, *, upload_rejected=None):
        """Public observations only, never reviewed actions or recipe text."""
        with closing(self._connect()) as conn, conn:
            conn.execute(
                "INSERT INTO public_package_status_v1 VALUES (?, ?, ?, ?, ?, ?) "
                "ON CONFLICT(account, api_version, github) DO UPDATE SET "
                "state=excluded.state, checked_at=excluded.checked_at, pushed_at=excluded.pushed_at",
                (account.casefold(), API_VERSION, github.casefold(), state, checked_at, pushed_at),
            )

            key = (account.casefold(), API_VERSION, github.casefold())
            if upload_rejected:
                conn.execute("INSERT OR IGNORE INTO public_package_upload_rejection_v1 VALUES (?, ?, ?)", key)
            elif upload_rejected is False:
                conn.execute("DELETE FROM public_package_upload_rejection_v1 WHERE account = ? "
                             "AND api_version = ? AND github = ?", key)

    def load_package_statuses(self, account, names, *, include_upload_rejections=False):
        keys = tuple(dict.fromkeys(name.casefold() for name in names))
        if not keys:
            return {}
        with closing(self._connect()) as conn:
            rows = conn.execute(
                "SELECT s.github, s.state, s.checked_at, s.pushed_at, r.github IS NOT NULL "
                "FROM public_package_status_v1 s LEFT JOIN public_package_upload_rejection_v1 r "
                "ON s.account = r.account AND s.api_version = r.api_version AND s.github = r.github "
                "WHERE s.account = ? AND s.api_version = ? AND s.github IN (" +
                ",".join("?" for _ in keys) + ")", (account.casefold(), API_VERSION, *keys),
            ).fetchall()
        if include_upload_rejections:
            return {name: (state, checked, pushed, bool(rejected)) for name, state, checked, pushed, rejected in rows}
        return {name: (state, checked, pushed) for name, state, checked, pushed, _ in rows}

    def invalidate_package_status(self, account, github):
        with closing(self._connect()) as conn, conn:
            conn.execute(
                "DELETE FROM public_package_status_v1 WHERE account = ? AND api_version = ? AND github = ?",
                (account.casefold(), API_VERSION, github.casefold()),
            )
            conn.execute(
                "DELETE FROM public_package_upload_rejection_v1 WHERE account = ? AND api_version = ? AND github = ?",
                (account.casefold(), API_VERSION, github.casefold()),
            )


    def fork_pull_evidence(self, actor, repository):
        with closing(self._connect()) as conn:
            row = conn.execute("SELECT payload FROM github_fork_watch_v1 WHERE actor = ? AND repository = ?",
                               (actor.casefold(), repository.casefold())).fetchone()
        return json.loads(row[0]) if row else {}

    def fork_pull_scan(self, actor, repository):
        with closing(self._connect()) as conn:
            row = conn.execute("SELECT payload FROM github_fork_scan_v1 WHERE actor = ? AND repository = ?",
                               (actor.casefold(), repository.casefold())).fetchone()
        return json.loads(row[0]) if row else {}

    def observe_fork_pulls(self, actor, repository, evidence, *, scan=None):
        """Keep durable unread notices and merge only observed evidence."""
        with closing(self._connect()) as conn, conn:
            conn.execute("BEGIN IMMEDIATE")
            key = (actor.casefold(), repository.casefold())
            row = conn.execute("SELECT payload FROM github_fork_watch_v1 WHERE actor = ? AND repository = ?", key).fetchone()
            previous = json.loads(row[0]) if row else {}
            merged = dict(previous)
            changes = []
            for name, value in evidence.items():
                old = previous.get(name) or {}
                notices = list(old.get("unread", ()))
                generation = int(old.get("generation", 0))
                events = []
                if old:
                    if value["state"] != old["state"]:
                        events.append(name + " · " + value["state"])
                    if value["reactions"] is not None and old.get("reactions") is not None:
                        if set(value["reactions"]) - set(old["reactions"]):
                            events.append(name + " · neue Upstream-Reaktion")
                elif row and value["state"] == "open":
                    events.append(name + " · neuer beobachteter PR")
                for event in events:
                    generation += 1
                    notices.append([str(generation), event])
                    changes.append(event)
                seen = old.get("reactions")
                if value["reactions"] is not None:
                    seen = sorted(set(seen or ()) | set(value["reactions"]))
                merged.pop(name, None)
                merged[name] = dict(value, reactions=seen, unread=notices[-30:], generation=generation,
                                    reaction_checked=value.get("reaction_checked") or old.get("reaction_checked", ""),
                                    verdict=value.get("verdict") if value["reactions"] is not None else old.get("verdict", ""),
                                    reaction_pages=value.get("reaction_pages", {}) if value["reactions"] is not None else old.get("reaction_pages", {}),
                                    review_votes=value.get("review_votes", {}) if value["reactions"] is not None else old.get("review_votes", {}))
            # Never evict an open or unread PR just because it falls off page one.
            closed = [key for key, v in merged.items() if v["state"] != "open" and not v.get("unread")]
            for name in closed[:-300]:
                del merged[name]
            conn.execute("INSERT INTO github_fork_watch_v1 VALUES (?, ?, ?) "
                         "ON CONFLICT(actor, repository) DO UPDATE SET payload=excluded.payload",
                         (*key, json.dumps(merged)))
            if scan is not None:
                conn.execute("INSERT INTO github_fork_scan_v1 VALUES (?, ?, ?) "
                             "ON CONFLICT(actor, repository) DO UPDATE SET payload=excluded.payload",
                             (*key, json.dumps(scan)))
            return tuple(changes)

    def acknowledge_fork_pulls(self, actor, repository, observed):
        """Clear only notice generations actually presented to the user."""
        with closing(self._connect()) as conn, conn:
            conn.execute("BEGIN IMMEDIATE")
            key = (actor.casefold(), repository.casefold())
            row = conn.execute("SELECT payload FROM github_fork_watch_v1 WHERE actor = ? AND repository = ?", key).fetchone()
            if not row:
                return
            data = json.loads(row[0])
            tokens = {(name, str(generation)) for name, generation, _ in observed}
            for name, value in data.items():
                value["unread"] = [notice for notice in value.get("unread", ())
                                   if (name, notice[0]) not in tokens]
            conn.execute("UPDATE github_fork_watch_v1 SET payload = ? WHERE actor = ? AND repository = ?",
                         (json.dumps(data), *key))

    @staticmethod
    def _setup_json(value):
        return json.dumps(value, sort_keys=True, ensure_ascii=False)

    def create_package_setup(self, account, job_id, plan, *, complete=False):
        payload = self._setup_json({"plan": plan, "steps": {}, "complete": complete, "cancelled": False})
        with closing(self._connect()) as conn, conn:
            conn.execute("INSERT OR IGNORE INTO package_setup_v1 VALUES (?, ?, ?, ?)",
                         (account.casefold(), API_VERSION, job_id, payload))

    def load_package_setup(self, account, job_id):
        with closing(self._connect()) as conn:
            row = conn.execute("SELECT payload FROM package_setup_v1 WHERE account = ? "
                               "AND api_version = ? AND job_id = ?",
                               (account.casefold(), API_VERSION, job_id)).fetchone()
        return json.loads(row[0]) if row is not None else None

    def list_package_setups(self, account):
        with closing(self._connect()) as conn:
            rows = conn.execute("SELECT job_id, payload FROM package_setup_v1 "
                                "WHERE account = ? AND api_version = ?",
                                (account.casefold(), API_VERSION)).fetchall()
        return tuple((key, json.loads(payload)) for key, payload in rows)

    def update_package_setup(self, account, job_id, before, desired):
        """Compare-and-swap; competing workers cannot claim the same step."""
        with closing(self._connect()) as conn, conn:
            result = conn.execute("UPDATE package_setup_v1 SET payload = ? "
                                  "WHERE account = ? AND api_version = ? AND job_id = ? AND payload = ?",
                                  (self._setup_json(desired), account.casefold(), API_VERSION,
                                   job_id, self._setup_json(before)))
            if result.rowcount != 1:
                raise ValueError("Paketierungsauftrag wurde zwischenzeitlich geändert; erneut lesen.")

    def cancel_package_setup(self, account, job_id):
        before = self.load_package_setup(account, job_id)
        if before is not None:
            self.update_package_setup(account, job_id, before, dict(before, cancelled=True))


    @staticmethod
    def _setup_step_identity(plan, step):
        if plan.get("kind") == "sync-commit":
            return None
        if plan.get("kind") == "sync-build":
            if step.startswith("sync-import:"):
                item = plan["imports"][int(step.split(":", 1)[1])]
                return ("sync-import", item["repository"], item["import_link"])
            if step == "sync-build":
                return ("build", plan["name"].casefold(), plan["draft"]["sync_target"], plan["series"].rsplit("/", 1)[-1])
            return None
        if plan.get("kind") == "repair-build":
            p = plan["receipt"]["repair"]
            if step == "repair-recipe" and p.get("recipe_update"):
                return (step, p["recipe"])
            if step == "repair-import":
                return (step, p["lp_repository"], p["import_link"], p["branch"], plan["receipt"]["commit"])
            if step == "repair-build":
                return (step, p["recipe"], p["archive"], p["series"], plan["receipt"]["commit"])
            return None
        primary = plan["project"]
        if step == "project":
            return ("project", primary["project"].casefold())
        if step in ("import", "packaging_import"):
            source = plan.get("packaging_project") if step == "packaging_import" else primary
            return ("import", source["project"].casefold(), source["import_name"].casefold()) if source else None
        if step == "recipe":
            return ("recipe", primary["recipe_name"].casefold())
        if step.startswith("build:"):
            return ("build", primary["recipe_name"].casefold(), plan["recipe"]["target"], step[6:])
        return None

    def claim_package_setup_step(self, account, job_id, before, step):
        """Atomically reserve a remote write across all jobs of this account."""
        identity = self._setup_step_identity(before["plan"], step)
        if identity is None or step in before["steps"]:
            return None
        with closing(self._connect()) as conn, conn:
            conn.execute("BEGIN IMMEDIATE")
            rows = conn.execute("SELECT job_id, payload FROM package_setup_v1 "
                                "WHERE account = ? AND api_version = ?",
                                (account.casefold(), API_VERSION)).fetchall()
            current = next((payload for key, payload in rows if key == job_id), None)
            if current != self._setup_json(before):
                raise ValueError("Paketierungsauftrag wurde zwischenzeitlich geändert; erneut lesen.")
            for key, payload in rows:
                if key == job_id:
                    continue
                other = json.loads(payload)
                for other_step, receipt in other["steps"].items():
                    unresolved = receipt["state"] == "unconfirmed" or (
                        identity[0] == "build" and receipt["state"] == "accepted")
                    if unresolved and self._setup_step_identity(other["plan"], other_step) == identity:
                        # Even a cancelled job can have an accepted/uncertain POST.
                        # Remote observation, not a second plan, resolves this.
                        return None
            desired = dict(before, steps=dict(before["steps"], **{step: {"state": "unconfirmed", "link": ""}}))
            conn.execute("UPDATE package_setup_v1 SET payload = ? WHERE account = ? AND api_version = ? AND job_id = ?",
                         (self._setup_json(desired), account.casefold(), API_VERSION, job_id))
            return desired
