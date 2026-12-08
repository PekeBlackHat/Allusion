"""Disposable UI preview; mock research, no access to the real archive."""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import json
import argparse
import tempfile
from unittest.mock import patch
import server
import allusion
from allusion import AllusionAgent, SourceDoc, SearchResult
from access_control import AccessStore

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('--tree-leaves', type=int, default=1, help='Saved reports for canopy previews')
parser.add_argument('--port', type=int, default=8767, help='Loopback port for the isolated preview')
options = parser.parse_args()

with tempfile.TemporaryDirectory(prefix='allusion-ui-preview-') as temp:
    root = Path(temp)
    store, owner_key = AccessStore.initialize(root / 'access.json')
    recipient = store.issue('Preview researcher')
    empty_recipient = store.issue('Preview empty library')
    blocked = store.issue('Preview blocked recipient')
    store.set_blocked(blocked['id'], True)
    server.ARCHIVE = root / 'research_archive'
    allusion.ARCHIVE = server.ARCHIVE
    original_explore = AllusionAgent.explore
    def mock_explore(self, topic, max_results=10, progress=None, source_focus='all', **options):
        documents = [
            SourceDoc(title='Letter from a Roman soldier — UI fixture', url='https://example.org/letter', domain='example.org', source_metadata={'creator':'A Roman soldier','item_date':'150 CE','publication_date':'2024','document_type':'Letter'}, text='Transcription:\nRoman correspondence describes military service along distant provincial frontiers. Roman letters also describe family obligations during extended military service. '*10),
            SourceDoc(title='Historical analysis of Roman correspondence — UI fixture', url='https://example.org/analysis', domain='example.org', text='This article examines Roman correspondence and social mobility within military communities. Roman correspondence describes military service along distant provincial frontiers. '*10),
            SourceDoc(title='Catalogue record: Roman correspondence — UI fixture', url='https://example.org/collection', domain='example.org', text='Roman correspondence records supply requests during winter campaigns along provincial frontiers. '*10),
        ]
        self.delay_seconds = 0
        with patch.object(self, 'search', return_value=[SearchResult(title=d.title,url=d.url) for d in documents]), patch.object(self, 'fetch_text', side_effect=lambda result: next(d.model_copy(deep=True) for d in documents if d.url==result.url)):
            return original_explore(self, topic, max_results=max_results, progress=progress, source_focus=source_focus, **options)
    with patch.object(AllusionAgent, 'explore', mock_explore):
        server.BUSY.acquire()
        server.JOBS['preview-run'] = {'status':'running','owner':recipient['id']}
        store.history.start('preview-run', recipient['id'], '[UI TEST] Roman correspondence', 'primary')
        server.run_research('preview-run', '[UI TEST] Roman correspondence', 10, False, recipient['id'], store, 'primary')
        seed = server.read_report(server.JOBS['preview-run']['report_id'])
        subjects = ['Medieval pigments', 'Bird migration', 'Fermentation aromas', 'Ancient astronomy', 'Ceramic glazes', 'Musical notation']
        for i in range(1, min(1200, options.tree_leaves)):
            report_id = f'preview-folio-{i:03}'
            folder = server.ARCHIVE / report_id
            folder.mkdir()
            report = seed.model_copy(update={'topic': f'[UI TEST] {subjects[i % len(subjects)]} — folio {i}', 'generated_at': f'2026-09-{1 + i % 28:02}T12:00:00'})
            (folder / 'data.json').write_text(report.model_dump_json(), encoding='utf-8')
            store.data['reports'][report_id] = recipient['id']
        store.save()  # Seed the disposable fixture before serving, without hundreds of file replacements.
        httpd = server.BoundedHTTPServer(('127.0.0.1', options.port), server.Handler)
        httpd.access_store = store
        print(json.dumps({'url':f'http://127.0.0.1:{options.port}','owner':owner_key,'recipient':recipient['token'],'empty_recipient':empty_recipient['token']}), flush=True)
        try:
            httpd.serve_forever()
        finally:
            httpd.server_close()
