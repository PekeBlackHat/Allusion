"""Opt-in clean ZIP installation and real-model map smoke test.

Installs dependencies and downloads the model into a temporary extraction.
Only authored fixture reports are used; external discovery is controlled.
Run with Python on Windows or Mac. This is not a live-web quality benchmark.
"""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]


def probe(app):
    sys.path.insert(0, str(app))
    import http.client
    import threading
    import time
    import numpy as np
    import server
    import semantic_local
    import serendipity
    from allusion import AllusionReport, SourceDoc
    from app_paths import ARCHIVE, DATA_ROOT

    assert DATA_ROOT == app
    for module in (server, semantic_local, serendipity):
        assert Path(module.__file__).resolve().parent == app
    assert not (DATA_ROOT / '.allusion/models').exists(), 'Model cache must start empty'
    vectors = semantic_local.embed(['Water moves through narrow channels.', 'Hydraulic resistance limits flow.'])
    assert vectors.shape == (2, 384) and np.isfinite(vectors).all()
    assert np.allclose(np.linalg.norm(vectors, axis=1), 1, atol=1e-5)
    print('Fresh model download and CPU embedding passed.', flush=True)

    cases = [
        ('Microfluidic channel pressure loss',
         'Microfluidic channel pressure loss depends on hydraulic resistance that governs pressure gradients and fluid transport in narrow channels.'),
        ('Plant vascular fluid transport',
         'Plant vascular fluid transport depends on hydraulic resistance that governs pressure gradients in narrow channels inside living organisms.'),
    ]
    class NoFetch:
        def fetch_text(self, hit):
            raise AssertionError('Controlled mapping must not fetch external sources')

    def controlled_discover(report, problem, progress, **kwargs):
        return serendipity.discover(report, problem, progress, search=lambda params: {'results': []},
                                   web_search=False, agent=NoFetch(), **kwargs)

    server.discover_serendipity = controlled_discover
    httpd = server.ThreadingHTTPServer(('127.0.0.1', 0), server.Handler)
    httpd.access_store = None
    thread = threading.Thread(target=httpd.serve_forever, daemon=True)
    thread.start()

    def request(path, data=None, expected=200):
        connection = http.client.HTTPConnection('127.0.0.1', httpd.server_port, timeout=15)
        connection.request('GET' if data is None else 'POST', path,
                           None if data is None else json.dumps(data), {'Content-Type': 'application/json'})
        response = connection.getresponse()
        body = json.loads(response.read())
        connection.close()
        assert response.status == expected, (path, response.status, body)
        return body

    try:
        for endpoint in ('/api/reports', '/api/folders', '/api/news/topics'):
            assert request(endpoint) == []
        ids = []
        for i, (topic, passage) in enumerate(cases):
            report = AllusionReport(topic=topic, generated_at='2026-10-27T12:00:00', query=topic,
                sources=[SourceDoc(title=topic, url=f'https://fixture-{i}.example/paper',
                                   domain=f'fixture-{i}.example', text=passage)],
                themes=[], niche_signals=[], mainstream_signals=[], allusions=[], observations=[],
                analytical_findings=[], cautions=[], markdown='# Authored installation fixture')
            key = 'fixture-' + str(i)
            directory = ARCHIVE / key
            directory.mkdir(parents=True)
            (directory / 'data.json').write_text(report.model_dump_json(), encoding='utf-8')
            ids.append(key)
        folder_id = request('/api/folders', {'action': 'create', 'name': 'Installation check', 'report_ids': ids})['folder_id']
        branch_counts = []
        for attempt in range(2):
            job_id = request('/api/serendipity', {'folder_id': folder_id, 'action': 'build'}, expected=202)['job_id']
            deadline = time.monotonic() + 120
            while True:
                job = request('/api/jobs/' + job_id)
                if job['status'] != 'running':
                    break
                assert time.monotonic() < deadline, 'Map generation timed out'
                time.sleep(.2)
            assert job['status'] == 'complete', job
            folder = request('/api/folders/' + folder_id)
            mapping = folder['map']
            assert mapping['bridges'] and len(mapping['collection']['report_ids']) == 2
            assert all(b['source_anchor']['report_id'] in ids for b in mapping['bridges'])
            branch_counts.append(len(mapping['bridges']))
            # The folder's persisted map is the source for UI and JSON export.
            assert server.folder_store().get('local', folder_id)['map'] == mapping
            if attempt == 0:
                request('/api/serendipity', {'folder_id': folder_id, 'action': 'clear'})
                assert request('/api/folders/' + folder_id)['map'] is None
                assert len(request('/api/reports')) == 2
        print(json.dumps({'result': 'passed', 'branch_counts_build_and_rebuild': branch_counts,
                          'fresh_model': True, 'empty_initial_library': True,
                          'retrieval': 'controlled authored evidence; real local embeddings'}), flush=True)
    finally:
        httpd.shutdown()
        httpd.server_close()
        thread.join()


def main():
    if len(sys.argv) > 1 and sys.argv[1] == '--probe':
        probe(Path.cwd().resolve())
        return
    bundle = ROOT / 'dist/Allusion-Windows-Mac.zip'
    env = os.environ.copy()
    for name in ('ALLUSION_DATA_DIR', 'PYTHONPATH', 'HF_HUB_OFFLINE', 'TRANSFORMERS_OFFLINE'):
        env.pop(name, None)
    with tempfile.TemporaryDirectory(prefix='allusion-map-install-') as directory:
        with ZipFile(bundle) as archive:
            archive.extractall(directory)
        app = Path(directory) / 'Allusion'
        env['HF_HOME'] = str(Path(directory) / 'fresh-huggingface')
        env['HF_HUB_DISABLE_TELEMETRY'] = '1'
        env['HF_HUB_DISABLE_PROGRESS_BARS'] = '1'
        subprocess.run([sys.executable, 'bootstrap.py', '--setup-only'], cwd=app, env=env, check=True, timeout=600)
        python = app / ('.venv/Scripts/python.exe' if os.name == 'nt' else '.venv/bin/python')
        subprocess.run([str(python), str(Path(__file__).resolve()), '--probe'], cwd=app, env=env, check=True, timeout=600)


if __name__ == '__main__':
    main()
