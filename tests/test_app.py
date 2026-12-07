import tempfile
import unittest
from pathlib import Path

from fastapi.testclient import TestClient

import app
import graph_engine
import seed


class AppTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.temp_dir = tempfile.TemporaryDirectory()
        cls.original_graph_path = graph_engine.DATABASE_PATH
        cls.original_seed_path = seed.DATABASE_PATH
        test_database = Path(cls.temp_dir.name) / "conceptblocks.rl"
        graph_engine.DATABASE_PATH = test_database
        seed.DATABASE_PATH = test_database
        seed.seed_database()
        cls.client = TestClient(app.app)

    @classmethod
    def tearDownClass(cls) -> None:
        graph_engine.DATABASE_PATH = cls.original_graph_path
        seed.DATABASE_PATH = cls.original_seed_path
        cls.temp_dir.cleanup()

    def test_graph_snapshot_is_available_and_security_headers_are_set(self) -> None:
        response = self.client.get("/api/snapshot")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(response.json()["nodes"]), 28)
        self.assertIn("default-src 'self'", response.headers["content-security-policy"])
        self.assertEqual(response.headers["x-content-type-options"], "nosniff")

    def test_invalid_project_returns_a_clear_client_error(self) -> None:
        response = self.client.get(
            "/api/readiness",
            params={"kid_id": "kid_1", "project_id": "not-a-project"},
        )

        self.assertEqual(response.status_code, 400)
        self.assertIn("Unknown project", response.json()["error"])

    def test_oversized_request_body_is_rejected(self) -> None:
        response = self.client.post(
            "/api/diagnose",
            content=b"x" * 20_001,
            headers={"content-type": "application/json"},
        )

        self.assertEqual(response.status_code, 413)


if __name__ == "__main__":
    unittest.main()
