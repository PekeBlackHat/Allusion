"""Disposable UI preview of authored-fixture results; no user archive or retrieval."""
import copy
import json
from pathlib import Path
import sys
import tempfile

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import server
from allusion import AllusionReport

if __name__=='__main__':
    validation=json.loads(Path('.allusion/folder-embedding-validation.json').read_text(encoding='utf-8'))
    mapping=validation['larger_folders'][-1]['map']
    with tempfile.TemporaryDirectory(prefix='allusion-manuscript-preview-') as root:
        server.ARCHIVE=Path(root)
        ids=[]
        for i in range(30):
            rid='large-'+str(i);ids.append(rid);target=server.ARCHIVE/rid;target.mkdir()
            report=AllusionReport(topic='Authored comparison '+str(i+1),query='Authored comparison',generated_at='2026-10-25T12:00:00',sources=[],themes=[],niche_signals=[],mainstream_signals=[],allusions=[],observations=[],analytical_findings=[],cautions=['Synthetic validation fixture, not live research.'],markdown='# Authored comparison')
            (target/'data.json').write_text(report.model_dump_json(),encoding='utf-8')
        folder_id=server.folder_store().create('local','An atlas of hidden connections',ids)
        folder=server.folder_store().get('local',folder_id)
        mapping['collection']={'name':folder['name'],'report_ids':ids,'focus':''}
        server.folder_store().save_map('local',folder['id'],folder['revision'],mapping)
        server.discover_serendipity=lambda *args,**kwargs:copy.deepcopy(mapping)
        server.main()
