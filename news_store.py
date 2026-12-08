"""Per-recipient saved news topics; refresh is user-triggered, never scheduled."""
import json
import sqlite3
import uuid
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from app_paths import DATA_ROOT
from news import NewsOptions
from historical_sources import canonical_url


class NewsStore:
    def __init__(self, path=None):
        self.path = Path(path) if path else DATA_ROOT / '.allusion' / 'news.sqlite3'
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self.connect() as db:
            db.execute('CREATE TABLE IF NOT EXISTS watches (id TEXT PRIMARY KEY, owner TEXT NOT NULL, topic TEXT NOT NULL, options TEXT NOT NULL, seen TEXT NOT NULL, visited TEXT NOT NULL)')

    @contextmanager
    def connect(self):
        db = sqlite3.connect(self.path, timeout=10)
        try:
            with db:
                yield db
        finally:
            db.close()

    def list(self, owner):
        with self.connect() as db:
            rows = db.execute('SELECT id,topic,options,visited FROM watches WHERE owner=? ORDER BY rowid DESC', (owner or 'local',)).fetchall()
        return [dict(id=r[0],topic=r[1],options=json.loads(r[2]),visited=r[3]) for r in rows]

    def get(self, owner, key):
        with self.connect() as db:
            row = db.execute('SELECT topic,options,seen,visited FROM watches WHERE owner=? AND id=?', (owner or 'local', key)).fetchone()
        if not row:
            raise ValueError('Saved news topic not found.')
        return dict(topic=row[0],options=json.loads(row[1]),seen=json.loads(row[2]),visited=row[3])

    def save(self, owner, topic, options):
        if not isinstance(topic,str) or not 1<=len(topic.strip())<=4000:
            raise ValueError('Enter a topic between 1 and 4,000 characters.')
        settings = NewsOptions.model_validate(options or {}).model_dump_json()
        with self.connect() as db:
            db.execute('BEGIN IMMEDIATE')
            found=db.execute('SELECT id FROM watches WHERE owner=? AND topic=? AND options=?',(owner or 'local',topic.strip(),settings)).fetchone()
            if found:
                return found[0]
            if db.execute('SELECT count(*) FROM watches WHERE owner=?',(owner or 'local',)).fetchone()[0]>=20:
                raise ValueError('You can keep up to 20 saved news topics.')
            key=uuid.uuid4().hex
            db.execute('INSERT INTO watches VALUES (?,?,?,?,?,?)',(key,owner or 'local',topic.strip(),settings,'[]',''))
        return key

    def visit(self, owner, key, urls):
        with self.connect() as db:
            db.execute('BEGIN IMMEDIATE')
            row=db.execute('SELECT seen FROM watches WHERE owner=? AND id=?',(owner or 'local',key)).fetchone()
            if not row:
                raise ValueError('Saved news topic not found.')
            seen=list(dict.fromkeys(json.loads(row[0])+[canonical_url(u) for u in urls]))[-2000:]
            db.execute('UPDATE watches SET seen=?,visited=? WHERE owner=? AND id=?',
                       (json.dumps(seen),datetime.now(timezone.utc).isoformat(),owner or 'local',key))

    def remove(self, owner, key):
        with self.connect() as db:
            db.execute('DELETE FROM watches WHERE owner=? AND id=?',(owner or 'local',key))
