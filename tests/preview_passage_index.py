"""Disposable browser preview of the real three-source passage test."""
import json
import os
from pathlib import Path
import sys
import tempfile

if __name__ == '__main__':
    root=Path(__file__).resolve().parents[1]
    sys.path.insert(0,str(root))
    fixture=root/'.allusion/elephant-source-test'
    with tempfile.TemporaryDirectory(prefix='allusion-passages-') as directory:
        os.environ['ALLUSION_DATA_DIR']=directory
        import server
        mapping=json.loads((fixture/'map.json').read_text(encoding='utf-8'))
        ids=['morgan','druce','tropper-preview']
        for key in ids:
            target=server.ARCHIVE/key
            target.mkdir(parents=True)
            (target/'data.json').write_text((fixture/(key+'.json')).read_text(encoding='utf-8'),encoding='utf-8')
        store=server.folder_store()
        folder_id=store.create('local','Elephants, imagery & Maccabees',ids)
        snapshot=store.get('local',folder_id)
        mapping['collection']=dict(id=folder_id,name=snapshot['name'],revision=snapshot['revision'],report_ids=ids)
        store.save_map('local',folder_id,snapshot['revision'],mapping)
        server.main()
