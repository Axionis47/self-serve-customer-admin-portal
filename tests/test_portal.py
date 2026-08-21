from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from fastapi.testclient import TestClient

from portal.bootstrap import create_app


class PortalTests(TestCase):
    def setUp(self):
        self.directory = TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.database = Path(self.directory.name) / "portal.sqlite3"
        self.app = create_app(self.database)
        self.client = self.new_client()

    def new_client(self, address: str = "127.0.0.1") -> TestClient:
        client = TestClient(self.app, base_url="http://127.0.0.1", client=(address, 50000))
        self.addCleanup(client.close)
        return client

    def sign_in(self, account: str, client: TestClient | None = None) -> None:
        if client is None:
            client = self.client
        result = client.post("/api/session", json={"account": account})
        self.assertEqual(result.status_code, 200, result.text)
        self.assertIn("HttpOnly", result.headers["set-cookie"])

    def test_session_needed_and_demo_sign_in_is_loopback_only(self):
        self.assertEqual(self.client.get("/api/versions/prompt").status_code, 401)
        remote = self.new_client("192.0.2.10")
        self.assertEqual(remote.post("/api/session", json={"account": "maya"}).status_code, 404)

    def test_viewer_cannot_publish_or_roll_back(self):
        self.sign_in("elliot")
        self.assertEqual(self.client.get("/api/versions/prompt").status_code, 200)
        self.assertEqual(self.client.put("/api/versions/prompt", json={
            "expected_version": 3, "body": "Viewer should not publish",
        }).status_code, 403)
        self.assertEqual(self.client.post("/api/versions/prompt/rollback", json={
            "expected_version": 3, "version": 2,
        }).status_code, 403)

    def test_publish_and_rollback_preserve_history_and_actor(self):
        self.sign_in("maya")
        base = self.client.get("/api/versions/prompt").json()["versions"][0]
        result = self.client.put("/api/versions/prompt", json={"expected_version": 3, "body": "A reviewed prompt."})
        self.assertEqual(result.status_code, 200, result.text)
        self.assertEqual(result.json()["actor"], "Maya Chen")
        rolled_back = self.client.post("/api/versions/prompt/rollback", json={"expected_version": 4, "version": 3})
        self.assertEqual(rolled_back.status_code, 200, rolled_back.text)
        self.assertEqual(rolled_back.json()["number"], 5)
        self.assertEqual(rolled_back.json()["restored_from"], 3)
        self.assertEqual(rolled_back.json()["content"], base["content"])
        history = self.client.get("/api/versions/prompt").json()["versions"]
        self.assertEqual([item["number"] for item in history], [5, 4, 3, 2, 1])
        self.assertIn("A reviewed prompt.", str(history[1]["content"]))
        with TestClient(create_app(self.database), base_url="http://127.0.0.1", client=("127.0.0.1", 50000)) as reopened:
            self.sign_in("maya", reopened)
            self.assertEqual(reopened.get("/api/versions/prompt").json()["versions"][0]["number"], 5)

    def test_concurrent_config_writes_commit_once(self):
        self.sign_in("maya")
        other = self.new_client()
        self.sign_in("maya", other)

        def update(client, timeout):
            return client.put("/api/versions/config", json={
                "expected_version": 2, "model": "relay-small", "temperature": 0.2,
                "max_tokens": 768, "timeout_ms": timeout,
            })

        with ThreadPoolExecutor(max_workers=2) as executor:
            first = executor.submit(update, self.client, 6000)
            second = executor.submit(update, other, 7000)
            self.assertEqual(sorted([first.result().status_code, second.result().status_code]), [200, 409])
        history = self.client.get("/api/versions/config").json()["versions"]
        self.assertEqual([item["number"] for item in history], [3, 2, 1])
        self.assertIn(history[0]["content"]["timeout_ms"], {6000, 7000})

    def test_trace_and_prompt_access_stay_in_tenant(self):
        self.sign_in("riley")
        juniper_trace = self.client.get("/api/traces").json()["traces"][0]["id"]
        self.assertIn("Juniper Logistics", self.client.get("/api/versions/prompt").text)
        self.sign_in("maya")
        self.assertNotIn("Juniper Logistics", self.client.get("/api/versions/prompt").text)
        self.assertEqual(self.client.get("/api/traces/" + juniper_trace).status_code, 404)

    def test_trace_filters_and_redaction(self):
        self.sign_in("maya")
        failures = self.client.get("/api/traces", params={"status": "error", "q": "refund"}).json()["traces"]
        self.assertEqual(len(failures), 1)
        detail = self.client.get("/api/traces/" + failures[0]["id"])
        self.assertEqual(detail.status_code, 200)
        self.assertEqual(len(detail.json()["spans"]), 4)
        self.assertIn("http.response.status_code", detail.text)
        self.assertNotIn("secret-fixture", detail.text)
        self.assertNotIn("gen_ai.input.messages", detail.text)
        self.assertEqual(detail.headers["cache-control"], "no-store")

    def test_bad_settings_and_foreign_origin_are_rejected(self):
        self.sign_in("maya")
        invalid = self.client.put("/api/versions/config", json={
            "expected_version": 2, "model": "relay-small", "temperature": 3.0,
            "max_tokens": 768, "timeout_ms": 5000,
        })
        self.assertEqual(invalid.status_code, 422)
        forbidden = self.client.put(
            "/api/versions/prompt", headers={"Origin": "http://unrelated.example"},
            json={"expected_version": 3, "body": "Blocked"},
        )
        self.assertEqual(forbidden.status_code, 403)
