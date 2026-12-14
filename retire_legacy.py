"""One-time, offline retirement of the old topic store and saved editions."""
from contextlib import closing
import json
from pathlib import Path
import sqlite3


def _move(source, target):
    if target.exists() or target.is_symlink():
        raise FileExistsError(f'Archive already contains {target.name}. Originals retained.')
    target.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    source.rename(target)


def _unlink_memberships(library, archive):
    # Do this only after moving the reports. Resume even after a crash between
    # the rename and the commit. Shared audit history and Grafts are immutable.
    db_path = library / '.research-folders.sqlite3'
    if not db_path.is_file() or not (archive / 'reports').exists():
        return
    with closing(sqlite3.connect(db_path)) as db, db:
        db.execute('BEGIN IMMEDIATE')
        tables = {row[0] for row in db.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        db.row_factory = sqlite3.Row
        for item in (archive / 'reports').iterdir():
            if not item.is_dir() or (library / item.name).exists():
                continue
            rows = {}
            for table in ('members', 'report_titles'):
                if table in tables:
                    rows[table] = [dict(row) for row in db.execute(
                        f'SELECT * FROM {table} WHERE report_id=?', (item.name,))]
            if not any(rows.values()):
                continue
            meta = archive / (item.name + '.json')
            if not meta.exists():
                temp = meta.with_suffix('.tmp')
                temp.write_text(json.dumps(rows, ensure_ascii=False), encoding='utf-8')
                temp.replace(meta)
            elif json.loads(meta.read_text(encoding='utf-8')) != rows:
                raise ValueError('Archive metadata conflict. Folder records retained.')
            for row in rows.get('members', []):
                db.execute('UPDATE folders SET revision=revision+1 WHERE owner=? AND id=?',
                           (row['owner'], row['folder_id']))
            for table in rows:
                db.execute(f'DELETE FROM {table} WHERE report_id=?', (item.name,))


def archive_legacy(root):
    private = Path(root) / '.allusion'
    library = Path(root) / 'research_archive'
    archive = private / 'retired' / 'dispatches-v1'
    marker = private / '.retired-v1'
    if marker.exists():
        return
    # The server has bound its port but has not started accepting requests.
    # Preserve the database byte for byte including any recovery journals.
    for suffix in ('', '-wal', '-shm', '-journal'):
        store = private / ('news.sqlite3' + suffix)
        if store.exists():
            _move(store, archive / store.name)
    for path in library.glob('*/data.json'):
        if path.parent.is_symlink() or path.is_symlink() or path.parent.resolve().parent != library.resolve():
            continue
        try:
            data = json.loads(path.read_bytes())
        except (ValueError, UnicodeError):
            continue  # Unrecognized files always stay in place.
        if isinstance(data, dict) and data.get('mode') == 'news':
            _move(path.parent, archive / 'reports' / path.parent.name)
    _unlink_memberships(library, archive)
    private.mkdir(mode=0o700, parents=True, exist_ok=True)
    marker.touch()
