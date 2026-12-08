"""Verify the actual sharing bundle starts without the sender's saved state."""
from io import BytesIO
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from zipfile import ZipFile

from build_package import package_bytes


class CleanShareTests(unittest.TestCase):
    def test_extracted_bundle_has_empty_library_folders_and_news(self):
        with tempfile.TemporaryDirectory(prefix="allusion-clean-share-") as directory:
            with ZipFile(BytesIO(package_bytes())) as archive:
                for name in archive.namelist():
                    self.assertFalse(name.endswith((".sqlite3", ".db", ".log")), name)
                    self.assertNotIn("research_archive/", name)
                    self.assertNotIn(".allusion/", name)
                archive.extractall(directory)
            root = Path(directory) / "Allusion"
            env = os.environ.copy()
            # A new recipient does not inherit the sender's process environment.
            env.pop("ALLUSION_DATA_DIR", None)
            env.pop("PYTHONPATH", None)
            probe = r'''
import http.client, json, threading
from pathlib import Path
import server
from app_paths import DATA_ROOT
assert DATA_ROOT == Path.cwd().resolve()
httpd = server.ThreadingHTTPServer(('127.0.0.1', 0), server.Handler)
httpd.access_store = None
thread = threading.Thread(target=httpd.serve_forever, daemon=True)
thread.start()
result = {}
try:
    for path in ('/api/reports', '/api/folders', '/api/news/topics'):
        conn = http.client.HTTPConnection('127.0.0.1', httpd.server_port, timeout=5)
        conn.request('GET', path)
        response = conn.getresponse()
        assert response.status == 200, (path, response.status)
        result[path] = json.loads(response.read())
        conn.close()
    print(json.dumps(result))
finally:
    httpd.shutdown()
    httpd.server_close()
    thread.join()
'''
            run = subprocess.run([sys.executable, "-c", probe], cwd=root, env=env,
                                 capture_output=True, text=True, timeout=60)
            self.assertEqual(run.returncode, 0, run.stderr)
            state = json.loads(run.stdout)
            self.assertEqual(state, {"/api/reports": [], "/api/folders": [], "/api/news/topics": []})


if __name__ == "__main__":
    unittest.main()
