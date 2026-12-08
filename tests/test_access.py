import http.client
import json
import tempfile
import threading
import unittest
from pathlib import Path
from unittest.mock import patch
from io import BytesIO
from zipfile import ZipFile

from access_control import AccessStore
from build_package import package_bytes
import server


class SharedAccessTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.store, self.admin = AccessStore.initialize(Path(self.temp.name) / "access.json")
        self.first = self.store.issue("Alice")
        self.second = self.store.issue("Bob")
        self.httpd = server.ThreadingHTTPServer(("127.0.0.1", 0), server.Handler)
        self.httpd.access_store = self.store
        self.thread = threading.Thread(target=self.httpd.serve_forever, daemon=True)
        self.thread.start()

    def tearDown(self):
        self.httpd.shutdown()
        self.httpd.server_close()
        self.thread.join()
        self.temp.cleanup()

    def request(self, path, token="", data=None, origin=None):
        conn = http.client.HTTPConnection("127.0.0.1", self.httpd.server_port, timeout=5)
        headers = {"Content-Type": "application/json", "Authorization": "Bearer " + token}
        if origin:
            headers["Origin"] = origin
        conn.request("POST" if data is not None else "GET", path,
                     json.dumps(data) if data is not None else None, headers)
        response = conn.getresponse()
        status, body = response.status, response.read()
        conn.close()
        return status, body

    def test_keys_revoke_and_persist(self):
        token = self.first["token"]
        self.assertEqual(self.store.identify(token), self.first["id"])
        self.store.revoke(self.first["id"])
        self.assertIsNone(self.store.identify(token))
        loaded = AccessStore(self.store.path)
        self.assertIsNone(loaded.identify(token))
        self.assertEqual(loaded.identify(self.second["token"]), self.second["id"])
        self.assertNotIn(token, self.store.path.read_text())
        self.assertNotIn(self.admin, self.store.path.read_text())

    def test_api_requires_key_and_rechecks_revocation(self):
        self.assertEqual(self.request("/api/reports")[0], 401)
        self.assertEqual(self.request("/api/reports", self.first["token"])[0], 200)
        self.store.revoke(self.first["id"])
        for path in ("/api/reports", "/api/reports/example", "/api/jobs/example"):
            self.assertEqual(self.request(path, self.first["token"])[0], 401)
        self.assertEqual(self.request("/api/research", self.first["token"], {"topic": "test"})[0], 401)

    def test_global_pause_and_admin_restore(self):
        status, _ = self.request("/api/admin", self.admin, {"action": "disable", "disabled": True})
        self.assertEqual(status, 200)
        self.assertEqual(self.request("/api/reports", self.second["token"])[0], 401)
        self.assertEqual(self.request("/api/admin", self.admin)[0], 200)
        self.request("/api/admin", self.admin, {"action": "disable", "disabled": False})
        self.assertEqual(self.request("/api/reports", self.second["token"])[0], 200)

    def test_recipient_cannot_manage_access(self):
        self.assertEqual(self.request("/api/admin", self.first["token"])[0], 401)
        self.assertEqual(self.request("/api/admin", self.first["token"], {"action": "issue", "label": "intruder"})[0], 401)
        status, body = self.request("/api/admin", self.admin, {"action": "issue", "label": "Carol"})
        self.assertEqual(status, 200)
        issued = json.loads(body)
        self.assertEqual(self.store.identify(issued["token"]), issued["id"])
        self.assertNotIn(b'"hash"', self.request("/api/admin", self.admin)[1])

    def test_reports_and_jobs_are_isolated(self):
        self.store.attach_report("alice-report", self.first["id"])
        self.assertEqual(self.request("/api/reports/alice-report", self.second["token"])[0], 404)
        with server.LOCK:
            server.JOBS["alice-job"] = {"status": "running", "owner": self.first["id"]}
        try:
            self.assertEqual(self.request("/api/jobs/alice-job", self.second["token"])[0], 404)
            status, body = self.request("/api/jobs/alice-job", self.first["token"])
            self.assertEqual(status, 200)
            self.assertNotIn(b'"owner"', body)
        finally:
            with server.LOCK:
                server.JOBS.pop("alice-job", None)

    def test_tree_library_contains_only_the_recipients_saved_reports(self):
        agent = server.AllusionAgent(delay_seconds=0)
        with patch.object(agent, 'search', return_value=[]):
            report = agent.explore('A saved question')
        archive = Path(self.temp.name) / 'archive'
        for report_id, owner in [('alice-root', self.first['id']),
                                 ('alice-followup', self.first['id']),
                                 ('bob-root', self.second['id'])]:
            folder = archive / report_id
            folder.mkdir(parents=True)
            (folder / 'data.json').write_text(report.model_dump_json(), encoding='utf-8')
            self.store.attach_report(report_id, owner)
        with patch.object(server, 'ARCHIVE', archive):
            for person, expected in [(self.first, {'alice-root', 'alice-followup'}),
                                     (self.second, {'bob-root'})]:
                status, body = self.request('/api/reports', person['token'])
                self.assertEqual(status, 200)
                self.assertEqual({r['id'] for r in json.loads(body)}, expected)
            self.assertEqual(self.request('/api/reports')[0], 401)

    def test_revocation_interrupts_work_before_next_fetch(self):
        job = "cancel-test"
        server.BUSY.acquire()
        server.JOBS[job] = {"status": "running"}

        def explore(instance, topic, max_results, progress):
            self.store.revoke(self.first["id"])
            progress("Read one source", 1, 2)
            self.fail("Revoked work continued")

        try:
            with patch.object(server.AllusionAgent, "explore", explore), patch.object(server, "save_report") as saved:
                server.run_research(job, "test", 10, False, self.first["id"], self.store)
                saved.assert_not_called()
            self.assertEqual(server.JOBS[job]["status"], "failed")
        finally:
            server.JOBS.pop(job, None)

    def test_cross_origin_admin_request_and_package_access_rejected(self):
        self.assertEqual(self.request("/api/admin", self.admin, origin="https://untrusted.example")[0], 403)
        self.assertEqual(self.request("/download/Allusion-Windows.zip", self.first["token"])[0], 404)
        self.assertEqual(self.request("/download/Allusion-Windows-Mac.zip", self.first["token"])[0], 404)

    def test_local_download_supports_new_and_legacy_names(self):
        self.httpd.access_store = None
        for path in ("/download/Allusion-Windows-Mac.zip", "/download/Allusion-Windows.zip"):
            status, body = self.request(path)
            self.assertEqual(status, 200)
            with ZipFile(BytesIO(body)) as archive:
                self.assertIn("Allusion/Start Allusion.command", archive.namelist())


class ShareBundleTests(unittest.TestCase):
    def test_bundle_is_complete_and_contains_no_private_state(self):
        with ZipFile(BytesIO(package_bytes())) as archive:
            names = archive.namelist()
            self.assertIn("Allusion/Start Allusion.cmd", names)
            self.assertIn("Allusion/Start Allusion.command", names)
            launcher = archive.getinfo("Allusion/Start Allusion.command")
            self.assertEqual(launcher.create_system, 3)
            self.assertEqual((launcher.external_attr >> 16) & 0o777, 0o755)
            self.assertNotIn(b"\r", archive.read(launcher))
            self.assertIn("Allusion/requirements-core.txt", names)
            self.assertIn("Allusion/config/stopwords.txt", names)
            for name in names:
                self.assertFalse(any(part in name for part in ("research_archive", ".allusion", ".env", ".git", ".venv")))
            self.assertIn(b"data:image/png;base64,", archive.read("Allusion/Allusion.html"))


if __name__ == "__main__":
    unittest.main()
