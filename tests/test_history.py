import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import server
from history_store import HistoryStore
import test_access


class HistoryPersistenceTests(unittest.TestCase):
    def test_history_persists_filters_pages_and_recovers_inflight_jobs(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "history.sqlite3"
            history = HistoryStore(path)
            history.start("a", "alice", "Roman letters", "primary")
            history.finish("a", "complete", "report-a")
            history.start("b", "bob", "Roman historiography", "secondary")
            loaded = HistoryStore(path)
            self.assertEqual(loaded.list(recipient="alice")["items"][0]["report_id"], "report-a")
            self.assertEqual(loaded.list(query="Roman")["total"], 2)
            self.assertEqual(len(loaded.list(offset=1, limit=1)["items"]), 1)
            self.assertEqual(loaded.list(query="%' OR 1=1 --")["total"], 0)
            loaded.recover()
            self.assertEqual(loaded.list(recipient="bob")["items"][0]["status"], "interrupted")
            self.assertEqual(loaded.recent_count("alice"), 1)


class OwnerHistoryTests(unittest.TestCase):
    setUp = test_access.SharedAccessTests.setUp
    tearDown = test_access.SharedAccessTests.tearDown
    request = test_access.SharedAccessTests.request
    def test_owner_only_history_and_report_access(self):
        self.store.history.start("a", self.first["id"], "Letters from Rome", "primary")
        self.assertEqual(self.request("/api/admin/history", self.first["token"])[0], 401)
        status, body = self.request("/api/admin/history?q=Rome", self.admin)
        self.assertEqual(status, 200)
        self.assertEqual(json.loads(body)["items"][0]["topic"], "Letters from Rome")
        self.assertEqual(self.request("/api/admin/history?offset=-1", self.admin)[0], 400)
        self.assertEqual(self.request("/api/admin/unknown", self.admin)[0], 404)
        self.store.attach_report("shared-report", self.first["id"])
        from unittest.mock import Mock
        report = Mock()
        report.model_dump.return_value = {"topic": "Letters from Rome"}
        with patch.object(server, "read_report", return_value=report) as reader:
            self.assertEqual(self.request("/api/admin/reports/shared-report", self.admin)[0], 200)
            self.assertEqual(self.request("/api/admin/reports/private-local-report", self.admin)[0], 404)
            self.assertEqual(self.request("/api/admin/reports/shared-report", self.second["token"])[0], 401)
            reader.assert_called_once_with("shared-report")

    def test_block_restore_and_permanent_revocation(self):
        data = {"action": "block", "id": self.first["id"], "blocked": True}
        self.assertEqual(self.request("/api/admin", self.admin, data)[0], 200)
        self.assertEqual(self.request("/api/reports", self.first["token"])[0], 401)
        self.assertEqual(self.request("/api/reports", self.second["token"])[0], 200)
        data["blocked"] = False
        self.assertEqual(self.request("/api/admin", self.admin, data)[0], 200)
        self.assertEqual(self.request("/api/reports", self.first["token"])[0], 200)
        self.store.revoke(self.first["id"])
        self.assertEqual(self.request("/api/admin", self.admin, data)[0], 400)

    def test_failed_job_is_retained_with_its_source_preference(self):
        with patch.object(server.AllusionAgent, "explore", side_effect=RuntimeError("test failure")) as explore:
            status, body = self.request("/api/research", self.first["token"], {"topic": "Ancient letters", "source_focus": "primary"})
            self.assertEqual(status, 202)
            self.assertTrue(server.BUSY.acquire(timeout=5))
            server.BUSY.release()
            item = self.store.history.list()["items"][0]
            self.assertEqual(item["id"], json.loads(body)["job_id"])
            self.assertEqual(item["status"], "failed")
            self.assertEqual(item["recipient"], self.first["id"])
            self.assertEqual(explore.call_args.kwargs["source_focus"], "primary")

    def test_rate_limit_persists_and_invalid_preference_is_rejected(self):
        self.assertEqual(self.request("/api/research", self.first["token"], {"topic": "Rome", "source_focus": []})[0], 400)
        for n in range(20):
            self.store.history.start(str(n), self.first["id"], "Rome", "all")
        with patch.object(server.AllusionAgent, "explore") as explore:
            self.assertEqual(self.request("/api/research", self.first["token"], {"topic": "Rome"})[0], 429)
            explore.assert_not_called()
        self.assertTrue(server.BUSY.acquire(timeout=1))
        server.BUSY.release()
