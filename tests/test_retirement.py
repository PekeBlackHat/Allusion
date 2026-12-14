"""Clean startup, upgrade and archival integrity without a real user profile."""
from http.client import HTTPConnection
import json
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory
import threading
import unittest
from unittest.mock import patch

import server
from research_folders import FolderStore
from retire_legacy import archive_legacy


class RetirementTests(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.private = self.root / '.allusion'
        self.library = self.root / 'research_archive'
        self.archive = self.private / 'retired' / 'dispatches-v1'

    def test_upgrade(self):
        self.private.mkdir()
        old = self.private / 'news.sqlite3'
        db = sqlite3.connect(old)
        db.execute('CREATE TABLE watches(id,owner,topic,options,seen,visited)')
        db.execute('INSERT INTO watches VALUES (1,"local","test","{}","[1]","date")')
        db.commit()
        db.close()
        original = old.read_bytes()
        for rid, mode in [('edition', 'news'), ('study', 'research')]:
            folder = self.library / rid
            folder.mkdir(parents=True)
            (folder / 'data.json').write_text(json.dumps(dict(mode=mode, topic='news')))
            (folder / 'report.md').write_text('original')
        store = FolderStore(self.library / '.research-folders.sqlite3')
        fid = store.create('local', 'Research', ['edition','study'])
        store.rename_report('local', 'edition', 'Saved title')
        with patch('retire_legacy._unlink_memberships', side_effect=OSError):
            self.assertRaises(OSError, archive_legacy, self.root)
        archive_legacy(self.root)
        archive_legacy(self.root)
        self.assertEqual((self.archive / old.name).read_bytes(), original)
        self.assertFalse(old.exists())
        self.assertEqual((self.archive / 'reports/edition/report.md').read_text(), 'original')
        self.assertFalse((self.library / 'edition').exists())
        self.assertTrue((self.library / 'study/data.json').exists())
        self.assertEqual(store.get('local',fid)['report_ids'], ['study'])
        self.assertEqual(json.loads((self.archive / 'edition.json').read_text())['report_titles'][0]['title'], 'Saved title')
        self.assertEqual(store.report_titles('local'), {})

    def test_clean_startup_no_jobs_or_outbound_requests(self):
        with patch.object(server,'ARCHIVE',self.library), patch('sys.argv',['server','--port','0']), \
                patch.object(server.BoundedHTTPServer,'serve_forever',lambda s:s.server_close()), \
                patch('threading.Thread.start') as jobs, patch('socket.socket.connect') as outbound:
            server.main()
            jobs.assert_not_called()
            outbound.assert_not_called()
        self.assertFalse(self.archive.exists())
        self.assertFalse((self.private/'news.sqlite3').exists())
        html = server.HTML.read_text(encoding='utf8')
        for token in ('/api/news/', 'news-options', 'dispatch-masthead', 'Notification.requestPermission', 'Dispatches · Niche news', 'open-dispatches', 'data-mode-choice'):
            self.assertNotIn(token, html, token)
        self.assertIn('id="binding-toggle"',html)
        self.assertIn('id="import-report"',html)

    def test_old_urls_only_redirect_and_api_is_gone(self):
        with server.BoundedHTTPServer(('127.0.0.1',0),server.Handler) as http:
            thread = threading.Thread(target=http.serve_forever,daemon=True)
            thread.start()
            try:
                for method,path,status in [('GET','/dispatches',302),('GET','/api/news/topics',404),
                    ('POST','/api/news/topics',404),('POST','/api/news/visit',404),('POST','/api/research',400)]:
                    conn = HTTPConnection('127.0.0.1',http.server_port,timeout=4)
                    conn.request(method,path,json.dumps(dict(mode='news',topic='test')) if method=='POST' else None,
                                 {'Content-Type':'application/json','Origin':f'http://127.0.0.1:{http.server_port}'})
                    result = conn.getresponse()
                    self.assertEqual(result.status,status,path)
                    if status==302:
                        self.assertEqual(result.getheader('Location'),'/#projects')
                    conn.close()
            finally:
                http.shutdown()
                thread.join()
