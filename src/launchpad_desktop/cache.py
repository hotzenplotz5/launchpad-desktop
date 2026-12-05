"""Complete, account-scoped snapshots of public PPA lists."""
import json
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
