"""Owner-visible activity for this service only; never device/browser history."""
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path


def now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


class HistoryStore:
    def __init__(self, path):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self.connect() as db:
            db.execute("""CREATE TABLE IF NOT EXISTS research (
                id TEXT PRIMARY KEY, recipient TEXT NOT NULL, topic TEXT NOT NULL,
                source_focus TEXT NOT NULL, started_at TEXT NOT NULL,
                finished_at TEXT, status TEXT NOT NULL, report_id TEXT)""")
            db.execute("CREATE INDEX IF NOT EXISTS recipient_date ON research(recipient, started_at)")

    @contextmanager
    def connect(self):
        db = sqlite3.connect(self.path, timeout=10)
        db.row_factory = sqlite3.Row
        try:
            with db:
                yield db
        finally:
            db.close()

    def start(self, job_id, recipient, topic, source_focus):
        with self.connect() as db:
            db.execute("INSERT INTO research VALUES (?, ?, ?, ?, ?, NULL, 'running', NULL)",
                       (job_id, recipient, topic, source_focus, now()))

    def finish(self, job_id, status, report_id=None):
        with self.connect() as db:
            db.execute("UPDATE research SET status=?, finished_at=?, report_id=? WHERE id=?",
                       (status, now(), report_id, job_id))

    def recover(self):
        # Called once at server startup; worker jobs do not survive a restart.
        with self.connect() as db:
            db.execute("UPDATE research SET status='interrupted', finished_at=? WHERE status='running'", (now(),))

    def recent_count(self, recipient):
        with self.connect() as db:
            return db.execute("SELECT count(*) FROM research WHERE recipient=? AND julianday(started_at) >= julianday('now', '-1 hour')", (recipient,)).fetchone()[0]

    def list(self, recipient="", query="", offset=0, limit=50):
        where = "WHERE (?='' OR recipient=?) AND instr(lower(topic), lower(?)) > 0"
        args = (recipient, recipient, query)
        with self.connect() as db:
            total = db.execute("SELECT count(*) FROM research " + where, args).fetchone()[0]
            rows = db.execute("SELECT * FROM research " + where +
                              " ORDER BY started_at DESC, rowid DESC LIMIT ? OFFSET ?",
                              (*args, limit, offset)).fetchall()
        return {"items": [dict(row) for row in rows], "total": total, "offset": offset, "limit": limit}
