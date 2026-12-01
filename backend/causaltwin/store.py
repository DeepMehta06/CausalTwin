"""SQLite persistence: experiments, jobs, key/value workspace state, and joblib artifacts for datasets and twins."""
import json
import os
import sqlite3
import threading
import time
import uuid
from pathlib import Path

import joblib

DATA_DIR = Path(os.environ.get("CAUSALTWIN_DATA_DIR", Path(__file__).resolve().parents[1] / "data"))


class Store:
    def __init__(self, data_dir: Path | None = None):
        self.dir = Path(data_dir or DATA_DIR)
        (self.dir / "artifacts").mkdir(parents=True, exist_ok=True)
        self.path = self.dir / "causaltwin.sqlite"
        self._lock = threading.RLock()
        self._conn = sqlite3.connect(self.path, check_same_thread=False)
        self._conn.row_factory = sqlite3.Row
        self._conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS experiments (id TEXT PRIMARY KEY, kind TEXT, created REAL, label TEXT, params TEXT, result TEXT);
            CREATE TABLE IF NOT EXISTS jobs (id TEXT PRIMARY KEY, kind TEXT, status TEXT, progress REAL, message TEXT, result_id TEXT, error TEXT, created REAL, finished REAL);
            CREATE TABLE IF NOT EXISTS kv (key TEXT PRIMARY KEY, value TEXT);
            CREATE TABLE IF NOT EXISTS datasets (id TEXT PRIMARY KEY, name TEXT, created REAL, summary TEXT);
            """
        )
        self._conn.commit()

    def _exec(self, sql: str, args: tuple = ()):
        with self._lock:
            cur = self._conn.execute(sql, args)
            self._conn.commit()
            return cur

    def _query(self, sql: str, args: tuple = ()):
        with self._lock:
            return self._conn.execute(sql, args).fetchall()

    def new_id(self, prefix: str) -> str:
        return f"{prefix}_{uuid.uuid4().hex[:10]}"

    def save_experiment(self, kind: str, label: str, params: dict, result: dict) -> str:
        eid = self.new_id("exp")
        self._exec("INSERT INTO experiments VALUES (?,?,?,?,?,?)", (eid, kind, time.time(), label, json.dumps(params, default=str), json.dumps(result, default=str)))
        return eid

    def list_experiments(self, kind: str | None = None, limit: int = 50) -> list[dict]:
        rows = self._query(
            "SELECT id, kind, created, label, params FROM experiments" + (" WHERE kind=?" if kind else "") + " ORDER BY created DESC LIMIT ?",
            ((kind, limit) if kind else (limit,)),
        )
        return [{"id": r["id"], "kind": r["kind"], "created": r["created"], "label": r["label"], "params": json.loads(r["params"])} for r in rows]

    def get_experiment(self, eid: str) -> dict | None:
        rows = self._query("SELECT * FROM experiments WHERE id=?", (eid,))
        if not rows:
            return None
        r = rows[0]
        return {"id": r["id"], "kind": r["kind"], "created": r["created"], "label": r["label"], "params": json.loads(r["params"]), "result": json.loads(r["result"])}

    def latest_experiment(self, kind: str) -> dict | None:
        rows = self._query("SELECT id FROM experiments WHERE kind=? ORDER BY created DESC LIMIT 1", (kind,))
        return self.get_experiment(rows[0]["id"]) if rows else None

    def create_job(self, kind: str) -> str:
        jid = self.new_id("job")
        self._exec("INSERT INTO jobs VALUES (?,?,?,?,?,?,?,?,?)", (jid, kind, "queued", 0.0, "queued", None, None, time.time(), None))
        return jid

    def update_job(self, jid: str, **fields) -> None:
        keys = ", ".join(f"{k}=?" for k in fields)
        self._exec(f"UPDATE jobs SET {keys} WHERE id=?", (*fields.values(), jid))

    def get_job(self, jid: str) -> dict | None:
        rows = self._query("SELECT * FROM jobs WHERE id=?", (jid,))
        return dict(rows[0]) if rows else None

    def list_jobs(self, limit: int = 20) -> list[dict]:
        return [dict(r) for r in self._query("SELECT * FROM jobs ORDER BY created DESC LIMIT ?", (limit,))]

    def fail_stale_jobs(self) -> None:
        self._exec("UPDATE jobs SET status='failed', error='interrupted by restart', finished=? WHERE status IN ('queued','running')", (time.time(),))

    def kv_set(self, key: str, value) -> None:
        self._exec("INSERT OR REPLACE INTO kv VALUES (?,?)", (key, json.dumps(value, default=str)))

    def kv_get(self, key: str, default=None):
        rows = self._query("SELECT value FROM kv WHERE key=?", (key,))
        return json.loads(rows[0]["value"]) if rows else default

    def save_dataset(self, ds, did: str | None = None) -> str:
        did = did or self.new_id("ds")
        joblib.dump(ds, self.dir / "artifacts" / f"{did}.joblib")
        self._exec("INSERT OR REPLACE INTO datasets VALUES (?,?,?,?)", (did, ds.name, time.time(), json.dumps(ds.summary(), default=str)))
        return did

    def load_dataset(self, did: str):
        p = self.dir / "artifacts" / f"{did}.joblib"
        return joblib.load(p) if p.exists() else None

    def list_datasets(self) -> list[dict]:
        return [{"id": r["id"], "name": r["name"], "created": r["created"], "summary": json.loads(r["summary"])} for r in self._query("SELECT * FROM datasets ORDER BY created DESC")]

    def save_twin(self, twin, tid: str | None = None) -> str:
        tid = tid or self.new_id("twin")
        joblib.dump(twin, self.dir / "artifacts" / f"{tid}.joblib")
        return tid

    def load_twin(self, tid: str):
        p = self.dir / "artifacts" / f"{tid}.joblib"
        return joblib.load(p) if p.exists() else None

    def reset(self) -> None:
        with self._lock:
            for t in ("experiments", "jobs", "kv", "datasets"):
                self._conn.execute(f"DELETE FROM {t}")
            self._conn.commit()
        for f in (self.dir / "artifacts").glob("*.joblib"):
            f.unlink()
