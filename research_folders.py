"""Account-scoped research organization; report files and ownership never move."""
from contextlib import contextmanager
from datetime import datetime, timezone
import json
from pathlib import Path
import sqlite3
import uuid
from hashlib import sha256
from historical_sources import source_identity as canonical_url


def branch_name_key(bridge):
    urls=sorted([canonical_url(bridge.get('url','')) or '',canonical_url((bridge.get('source_anchor') or {}).get('url','')) or ''])
    identity=[urls,str(bridge.get('mechanism','')).strip().casefold()]
    if bridge.get('intersection'):
        identity.append(sorted((canonical_url(e['source'].get('url','')) or '',e.get('phrase','').casefold())
                               for e in bridge['intersection'].get('evidence',[])))
    return sha256(json.dumps(identity).encode()).hexdigest()


class FolderStore:
    def __init__(self,path):
        self.path=Path(path);self.path.parent.mkdir(parents=True,exist_ok=True)
        with self.connect() as db:
            db.executescript('''CREATE TABLE IF NOT EXISTS folders(
                id TEXT PRIMARY KEY, owner TEXT NOT NULL, name TEXT NOT NULL,
                created TEXT NOT NULL, revision INTEGER NOT NULL DEFAULT 0,
                map_json TEXT, mapped_revision INTEGER);
                CREATE TABLE IF NOT EXISTS members(
                owner TEXT NOT NULL, report_id TEXT NOT NULL, folder_id TEXT NOT NULL,
                PRIMARY KEY(owner,report_id),
                FOREIGN KEY(folder_id) REFERENCES folders(id) ON DELETE CASCADE);
                CREATE INDEX IF NOT EXISTS folder_owner ON folders(owner);
                CREATE TABLE IF NOT EXISTS branch_names(
                folder_id TEXT NOT NULL, name_key TEXT NOT NULL, label TEXT NOT NULL,
                PRIMARY KEY(folder_id,name_key),
                FOREIGN KEY(folder_id) REFERENCES folders(id) ON DELETE CASCADE);''')

    @contextmanager
    def connect(self):
        db=sqlite3.connect(self.path,timeout=10);db.row_factory=sqlite3.Row
        db.execute('PRAGMA foreign_keys=ON')
        try:
            with db: yield db
        finally: db.close()

    def _folder(self,db,owner,folder_id):
        row=db.execute('SELECT * FROM folders WHERE id=? AND owner=?',(folder_id,owner)).fetchone()
        if row is None: raise FileNotFoundError('Folder not found.')
        return row

    def _name(self,name):
        if not isinstance(name,str) or not name.strip() or len(name.strip())>80 or any(ord(c)<32 for c in name):
            raise ValueError('Use a folder name of 1–80 characters.')
        return name.strip()

    def _summary(self,db,row,include_map=False):
        value={k:row[k] for k in ('id','name','created','revision')}
        value['report_ids']=[r[0] for r in db.execute('SELECT report_id FROM members WHERE owner=? AND folder_id=? ORDER BY report_id DESC',(row['owner'],row['id']))]
        value['has_map']=row['map_json'] is not None
        value['stale']=value['has_map'] and row['mapped_revision']!=row['revision']
        if include_map:
            value['map']=json.loads(row['map_json']) if row['map_json'] else None
            if value['map']:
                names=dict(db.execute('SELECT name_key,label FROM branch_names WHERE folder_id=?',(row['id'],)).fetchall())
                for bridge in value['map'].get('bridges',[]):
                    bridge['name_key']=branch_name_key(bridge)
                    bridge.pop('custom_label',None)
                    if bridge['name_key'] in names: bridge['custom_label']=names[bridge['name_key']]
        return value

    def rename_branch(self,owner,folder_id,branch_id,name_key,label):
        if not isinstance(label,str) or len(label.strip())>80 or any(ord(c)<32 for c in label):
            raise ValueError('Use a branch name of up to 80 characters, or leave it blank to restore the source phrase.')
        with self.connect() as db:
            db.execute('BEGIN IMMEDIATE');row=self._folder(db,owner,folder_id)
            mapping=json.loads(row['map_json']) if row['map_json'] else {}
            branch=next((b for b in mapping.get('bridges',[]) if b.get('id')==branch_id),None)
            if branch is None or branch_name_key(branch)!=name_key:
                raise RuntimeError('This connection changed. Reopen its map before naming it.')
            if label.strip():
                db.execute('INSERT OR REPLACE INTO branch_names VALUES(?,?,?)',(folder_id,name_key,label.strip()))
            else: db.execute('DELETE FROM branch_names WHERE folder_id=? AND name_key=?',(folder_id,name_key))

    def list(self,owner):
        with self.connect() as db:
            return [self._summary(db,r) for r in db.execute('SELECT * FROM folders WHERE owner=? ORDER BY name COLLATE NOCASE,id',(owner,)).fetchall()]

    def get(self,owner,folder_id):
        with self.connect() as db: return self._summary(db,self._folder(db,owner,folder_id),True)

    def _move(self,db,owner,report_ids,folder_id):
        if folder_id: self._folder(db,owner,folder_id)
        changed=set()
        for report_id in report_ids:
            old=db.execute('SELECT folder_id FROM members WHERE owner=? AND report_id=?',(owner,report_id)).fetchone()
            previous=old[0] if old else None
            if previous==folder_id: continue
            if previous: changed.add(previous)
            db.execute('DELETE FROM members WHERE owner=? AND report_id=?',(owner,report_id))
            if folder_id:
                db.execute('INSERT INTO members VALUES(?,?,?)',(owner,report_id,folder_id));changed.add(folder_id)
        for key in changed: db.execute('UPDATE folders SET revision=revision+1 WHERE owner=? AND id=?',(owner,key))

    def create(self,owner,name,report_ids=()):
        name=self._name(name);key=uuid.uuid4().hex
        with self.connect() as db:
            db.execute('BEGIN IMMEDIATE')
            if db.execute('SELECT count(*) FROM folders WHERE owner=?',(owner,)).fetchone()[0]>=200:
                raise ValueError('This workspace already has 200 folders.')
            db.execute('INSERT INTO folders(id,owner,name,created) VALUES(?,?,?,?)',(key,owner,name,datetime.now(timezone.utc).isoformat()))
            self._move(db,owner,report_ids,key)
        return key

    def rename(self,owner,folder_id,name):
        name=self._name(name)
        with self.connect() as db:
            db.execute('BEGIN IMMEDIATE');self._folder(db,owner,folder_id)
            db.execute('UPDATE folders SET name=?,revision=revision+1 WHERE id=? AND owner=?',(name,folder_id,owner))

    def move(self,owner,report_ids,folder_id):
        with self.connect() as db:
            db.execute('BEGIN IMMEDIATE');self._move(db,owner,report_ids,folder_id)

    def add_report(self,owner,folder_id,report_id):
        """Capacity check and assignment stay atomic if a folder changes mid-search."""
        with self.connect() as db:
            db.execute('BEGIN IMMEDIATE');self._folder(db,owner,folder_id)
            count=db.execute('SELECT count(*) FROM members WHERE owner=? AND folder_id=?',(owner,folder_id)).fetchone()[0]
            if count>=30: raise ValueError('This folder already contains 30 reports.')
            self._move(db,owner,[report_id],folder_id)

    def remove(self,owner,folder_id):
        with self.connect() as db:
            db.execute('BEGIN IMMEDIATE');self._folder(db,owner,folder_id)
            db.execute('DELETE FROM folders WHERE id=? AND owner=?',(folder_id,owner))

    def save_map(self,owner,folder_id,revision,value,refresh=True):
        with self.connect() as db:
            db.execute('BEGIN IMMEDIATE');row=self._folder(db,owner,folder_id)
            if row['revision']!=revision:
                raise RuntimeError('This folder changed while its map was running. Rebuild it to include the current reports; the previous map is preserved.')
            db.execute('UPDATE folders SET map_json=?,mapped_revision=? WHERE id=? AND owner=?',
                       (json.dumps(value,ensure_ascii=False) if value is not None else None,revision if refresh else row['mapped_revision'],folder_id,owner))
