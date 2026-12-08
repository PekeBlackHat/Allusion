import http.client
import json
import tempfile
import threading
import unittest
from pathlib import Path
from unittest.mock import patch

import server
from allusion import AllusionAgent


class HtmlServerTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.httpd = server.ThreadingHTTPServer(("127.0.0.1", 0), server.Handler)
        cls.thread = threading.Thread(target=cls.httpd.serve_forever, daemon=True)
        cls.thread.start()

    @classmethod
    def tearDownClass(cls):
        cls.httpd.shutdown()
        cls.httpd.server_close()
        cls.thread.join()

    def request(self, path, method="GET", data=None, headers=None):
        conn = http.client.HTTPConnection("127.0.0.1", self.httpd.server_port, timeout=5)
        body = json.dumps(data) if data is not None else None
        request_headers = {"Content-Type": "application/json", **(headers or {})}
        conn.request(method, path, body, request_headers)
        response = conn.getresponse()
        result = response.status, response.read()
        conn.close()
        return result

    def test_html_and_health_available(self):
        status, body = self.request("/")
        self.assertEqual(status, 200)
        self.assertIn(b'id="prompt"', body)
        status, body = self.request("/api/health")
        self.assertEqual(json.loads(body)["app"], "allusion")

    def test_no_arbitrary_file_serving(self):
        for path in ("/.env", "/server.py", "/api/reports/../../.env", "/api/reports/%2e%2e"):
            with self.subTest(path=path):
                self.assertEqual(self.request(path)[0], 404)

    def test_cross_site_and_rebinding_requests_rejected(self):
        for headers in ({"Origin": "https://example.org"}, {"Origin": "null"},
                        {"Host": "evil.example"}, {"Sec-Fetch-Site": "cross-site"}):
            with self.subTest(headers=headers):
                self.assertEqual(self.request("/api/reports", headers=headers)[0], 403)
                self.assertEqual(self.request("/api/research", "POST", {"topic": "tea"}, headers)[0], 403)

    def test_validates_request(self):
        for data in ({"topic": ""}, {"topic": "x" * 4001}, {"topic": "tea", "max_results": 200},
                     {"topic": "tea", "max_results": True}, {"topic": "tea", "include_social": "yes"}, []):
            with self.subTest(data=data):
                self.assertEqual(self.request("/api/research", "POST", data)[0], 400)

    def test_existing_archives_can_be_listed_and_opened(self):
        agent = AllusionAgent(delay_seconds=0)
        with patch.object(agent, "search", return_value=[]):
            report = agent.explore("ceramic glazes")
        with tempfile.TemporaryDirectory() as temp, patch.object(server, "ARCHIVE", Path(temp)):
            folder = Path(temp) / "sample-report"
            folder.mkdir()
            (folder / "data.json").write_text(report.model_dump_json(), encoding="utf-8")
            invalid = Path(temp) / "broken-report"
            invalid.mkdir()
            (invalid / "data.json").write_text("invalid", encoding="utf-8")
            status, body = self.request("/api/reports")
            self.assertEqual(status, 200)
            self.assertEqual(len(json.loads(body)), 1)
            self.assertEqual(json.loads(body)[0]['root_report_id'], 'sample-report')
            self.assertEqual(json.loads(body)[0]['parent_report_id'], '')
            status, body = self.request("/api/reports/sample-report")
            self.assertEqual(status, 200)
            self.assertEqual(json.loads(body)["topic"], "ceramic glazes")

    def test_job_progress_completion_and_busy_limit(self):
        started, release = threading.Event(), threading.Event()
        agent = AllusionAgent(delay_seconds=0)
        with patch.object(agent, "search", return_value=[]):
            report = agent.explore("test research")

        def explore(instance, topic, max_results, progress):
            progress("Read 1 of 2 sources", 1, 2)
            started.set()
            release.wait(5)
            return report

        with patch.object(server.AllusionAgent, "explore", explore), \
             patch.object(server, "save_report", return_value=Path("research_archive/test-report/report.md")):
            status, body = self.request("/api/research", "POST", {"topic": "test research", "max_results": 10})
            self.assertEqual(status, 202)
            job_id = json.loads(body)["job_id"]
            try:
                self.assertTrue(started.wait(3))
                status, body = self.request("/api/jobs/" + job_id)
                self.assertEqual(json.loads(body)["completed"], 1)
                self.assertEqual(self.request("/api/research", "POST", {"topic": "second"})[0], 409)
            finally:
                release.set()
            self.assertTrue(server.BUSY.acquire(timeout=5))
            server.BUSY.release()
            status, body = self.request("/api/jobs/" + job_id)
            self.assertEqual(json.loads(body)["status"], "complete")
            self.assertEqual(json.loads(body)["report_id"], "test-report")

    def test_failure_releases_worker(self):
        with patch.object(server.AllusionAgent, "explore", side_effect=RuntimeError("failure")):
            status, body = self.request("/api/research", "POST", {"topic": "test"})
            job_id = json.loads(body)["job_id"]
            self.assertTrue(server.BUSY.acquire(timeout=5))
            server.BUSY.release()
            self.assertEqual(json.loads(self.request("/api/jobs/" + job_id)[1])["status"], "failed")


if __name__ == "__main__":
    unittest.main()
