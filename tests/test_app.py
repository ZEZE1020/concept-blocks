import tempfile
import unittest
from pathlib import Path
import hashlib
import re

from sqlalchemy import create_engine
from sqlalchemy import delete as sqlalchemy_delete
from sqlalchemy.orm import sessionmaker
from fastapi.testclient import TestClient

import app
from conceptblocks.database import Base, get_db
from conceptblocks.models import Account, GroupEnrollment, LearningGroup, LearnerProfile, utc_now
from conceptblocks.security import hash_password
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
        cls.account_engine = create_engine(
            f"sqlite:///{Path(cls.temp_dir.name) / 'accounts.sqlite3'}",
            connect_args={"check_same_thread": False},
        )
        Base.metadata.create_all(cls.account_engine)
        cls.session_factory = sessionmaker(bind=cls.account_engine, expire_on_commit=False)

        def override_get_db():
            with cls.session_factory() as session:
                yield session

        app.app.dependency_overrides[get_db] = override_get_db
        with cls.session_factory() as session:
            guardian = Account(
                id="guardian-test",
                email="guardian@example.test",
                display_name="Test Guardian",
                role="guardian",
                password_hash=hash_password("test-password-with-12"),
                verified_at=utc_now(),
            )
            educator = Account(
                id="educator-test",
                email="educator@example.test",
                display_name="Test Educator",
                role="educator",
                password_hash=hash_password("educator-password-12"),
                verified_at=utc_now(),
            )
            session.add_all(
                [
                    guardian,
                    educator,
                    LearnerProfile(
                        id="kid_1",
                        guardian_id=guardian.id,
                        display_name="Sample learner",
                    ),
                    LearningGroup(
                        id="group-test",
                        educator_id=educator.id,
                        name="Test class",
                        join_code_hash=hashlib.sha256(b"ABCD123456").hexdigest(),
                        join_code_hint="3456",
                    ),
                ]
            )
            session.commit()
        cls.client = TestClient(app.app)

    @classmethod
    def tearDownClass(cls) -> None:
        app.app.dependency_overrides.clear()
        cls.account_engine.dispose()
        graph_engine.DATABASE_PATH = cls.original_graph_path
        seed.DATABASE_PATH = cls.original_seed_path
        cls.temp_dir.cleanup()

    def setUp(self) -> None:
        self.client.cookies.clear()
        with self.session_factory() as session:
            session.execute(sqlalchemy_delete(app.auth.AuthAttempt))
            session.commit()
        csrf = self.client.get("/api/auth/csrf").json()["csrf_token"]
        response = self.client.post(
            "/api/auth/login",
            json={"email": "guardian@example.test", "password": "test-password-with-12"},
            headers={"x-csrf-token": csrf},
        )
        self.assertEqual(response.status_code, 200)
        self.csrf = response.json()["csrf_token"]

    def test_graph_snapshot_is_available_and_security_headers_are_set(self) -> None:
        response = self.client.get("/api/snapshot")

        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.json()["nodes"])
        self.assertFalse(
            any({"Learner", "LearnerState"} & set(node["labels"]) for node in response.json()["nodes"])
        )
        self.assertIn("default-src 'self'", response.headers["content-security-policy"])
        self.assertEqual(response.headers["x-content-type-options"], "nosniff")

    def test_swagger_docs_allow_their_ui_assets_without_weakening_api_policy(self) -> None:
        docs = self.client.get("/docs")
        api = self.client.get("/api/auth/session")

        self.assertEqual(docs.status_code, 200)
        self.assertIn("Swagger UI", docs.text)
        self.assertIn(
            "https://cdn.jsdelivr.net",
            docs.headers["content-security-policy"],
        )
        self.assertIn("img-src 'self' data:", docs.headers["content-security-policy"])
        self.assertIn("'unsafe-inline'", docs.headers["content-security-policy"])
        self.assertIn('href="/icons/scribby.png"', docs.text)
        self.assertNotIn("fastapi.tiangolo.com/img/favicon.png", docs.text)
        self.assertNotIn("'unsafe-inline'", api.headers["content-security-policy"])

    def test_public_demo_reads_sample_learning_data_without_login(self) -> None:
        self.client.cookies.clear()

        readiness = self.client.get(
            "/api/readiness",
            params={"kid_id": "kid_1", "project_id": "pet-mood-meter"},
        )
        challenges = self.client.get("/api/challenges?kid_id=kid_1")

        self.assertEqual(readiness.status_code, 200)
        self.assertEqual(challenges.status_code, 200)
        self.assertTrue(challenges.json()["challenges"])

    def test_public_demo_cannot_write_sample_learner_progress(self) -> None:
        self.client.cookies.clear()
        csrf = self.client.get("/api/auth/csrf").json()["csrf_token"]

        response = self.client.put(
            "/api/progress",
            json={"kid_id": "kid_1", "concept_id": "variables", "status": "mastered"},
            headers={"x-csrf-token": csrf},
        )

        self.assertEqual(response.status_code, 401)

    def test_health_and_readiness_checks(self) -> None:
        self.client.cookies.clear()

        self.assertEqual(self.client.get("/healthz").json(), {"status": "ok"})
        self.assertEqual(self.client.get("/readyz").json(), {"status": "ready"})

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

    def test_learner_api_requires_sign_in(self) -> None:
        self.client.cookies.clear()

        response = self.client.get("/api/learners")

        self.assertEqual(response.status_code, 401)

    def test_guardian_owns_learner_and_educator_requires_enrollment(self) -> None:
        response = self.client.get(
            "/api/learner-insights",
            params={"kid_id": "kid_1"},
        )
        self.assertEqual(response.status_code, 200)

        self.client.cookies.clear()
        csrf = self.client.get("/api/auth/csrf").json()["csrf_token"]
        self.client.post(
            "/api/auth/login",
            json={"email": "educator@example.test", "password": "educator-password-12"},
            headers={"x-csrf-token": csrf},
        )
        response = self.client.get(
            "/api/learner-insights",
            params={"kid_id": "kid_1"},
        )
        self.assertEqual(response.status_code, 404)

        with self.session_factory() as session:
            session.add(
                GroupEnrollment(
                    group_id="group-test",
                    learner_id="kid_1",
                    guardian_id="guardian-test",
                )
            )
            session.commit()
        response = self.client.get(
            "/api/learner-insights",
            params={"kid_id": "kid_1"},
        )
        self.assertEqual(response.status_code, 200)

    def test_mutations_require_csrf_token(self) -> None:
        self.client.cookies.clear()
        response = self.client.post(
            "/api/learners",
            json={"display_name": "No CSRF"},
        )
        self.assertEqual(response.status_code, 403)

    def test_guardian_can_add_a_server_owned_learner(self) -> None:
        response = self.client.post(
            "/api/learners",
            json={"display_name": "  New explorer  "},
            headers={"x-csrf-token": self.csrf},
        )
        self.assertEqual(response.status_code, 201)
        learner = response.json()["learner"]
        self.assertEqual(learner["display_name"], "New explorer")
        with self.session_factory() as session:
            profile = session.get(LearnerProfile, learner["kid_id"])
            self.assertEqual(profile.guardian_id, "guardian-test")

    def test_email_verification_activates_adult_account_and_login(self) -> None:
        with self.assertLogs("conceptblocks.mail", level="INFO") as messages:
            response = self.client.post(
                "/api/auth/register",
                json={
                    "email": "newguardian@example.test",
                    "display_name": "New Guardian",
                    "role": "guardian",
                    "password": "a-new-password-long-enough",
                },
                headers={"x-csrf-token": self.csrf},
            )
        self.assertEqual(response.status_code, 201)
        match = re.search(r"verify=([A-Za-z0-9_-]+)", "\n".join(messages.output))
        self.assertIsNotNone(match)
        response = self.client.post(
            "/api/auth/verify",
            json={"token": match.group(1)},
            headers={"x-csrf-token": self.csrf},
        )
        self.assertEqual(response.status_code, 200)
        response = self.client.post(
            "/api/auth/login",
            json={
                "email": "newguardian@example.test",
                "password": "a-new-password-long-enough",
            },
            headers={"x-csrf-token": self.csrf},
        )
        self.assertEqual(response.status_code, 200)
        self.assertIn("httponly", response.headers["set-cookie"].lower())

    def test_validation_errors_do_not_echo_submitted_passwords(self) -> None:
        secret = "private-" + "x" * 130
        response = self.client.post(
            "/api/auth/register",
            json={
                "email": "long-password@example.test",
                "display_name": "Long Password",
                "role": "guardian",
                "password": secret,
            },
            headers={"x-csrf-token": self.csrf},
        )
        self.assertEqual(response.status_code, 422)
        self.assertNotIn(secret, response.text)

    def test_account_deletion_requires_password_confirmation(self) -> None:
        with self.session_factory() as session:
            session.add(
                Account(
                    id="deletable-account",
                    email="delete-me@example.test",
                    display_name="Delete me",
                    role="educator",
                    password_hash=hash_password("deletion-password-12"),
                    verified_at=utc_now(),
                )
            )
            session.commit()

        self.client.cookies.clear()
        csrf = self.client.get("/api/auth/csrf").json()["csrf_token"]
        self.client.post(
            "/api/auth/login",
            json={"email": "delete-me@example.test", "password": "deletion-password-12"},
            headers={"x-csrf-token": csrf},
        )
        csrf = self.client.cookies["conceptblocks_csrf"]
        response = self.client.request(
            "DELETE",
            "/api/auth/account",
            json={"password": "wrong-password"},
            headers={"x-csrf-token": csrf},
        )
        self.assertEqual(response.status_code, 400)
        response = self.client.request(
            "DELETE",
            "/api/auth/account",
            json={"password": "deletion-password-12"},
            headers={"x-csrf-token": csrf},
        )
        self.assertEqual(response.status_code, 204)
        with self.session_factory() as session:
            self.assertIsNone(session.get(Account, "deletable-account"))

    def test_class_code_requires_guardian_consent_and_can_be_revoked(self) -> None:
        response = self.client.post(
            "/api/groups/join",
            json={"code": "ABCD123456", "learner_id": "kid_1"},
            headers={"x-csrf-token": self.csrf},
        )
        self.assertEqual(response.status_code, 201)

        self.client.cookies.clear()
        csrf = self.client.get("/api/auth/csrf").json()["csrf_token"]
        self.client.post(
            "/api/auth/login",
            json={"email": "educator@example.test", "password": "educator-password-12"},
            headers={"x-csrf-token": csrf},
        )
        self.assertEqual(
            self.client.get(
                "/api/learner-insights",
                params={"kid_id": "kid_1"},
            ).status_code,
            200,
        )
        self.client.cookies.clear()
        csrf = self.client.get("/api/auth/csrf").json()["csrf_token"]
        self.client.post(
            "/api/auth/login",
            json={"email": "guardian@example.test", "password": "test-password-with-12"},
            headers={"x-csrf-token": csrf},
        )
        response = self.client.delete(
            "/api/groups/group-test/learners/kid_1",
            headers={"x-csrf-token": self.client.cookies["conceptblocks_csrf"]},
        )
        self.assertEqual(response.status_code, 204)
        self.client.cookies.clear()
        csrf = self.client.get("/api/auth/csrf").json()["csrf_token"]
        self.client.post(
            "/api/auth/login",
            json={"email": "educator@example.test", "password": "educator-password-12"},
            headers={"x-csrf-token": csrf},
        )
        self.assertEqual(
            self.client.get(
                "/api/learner-insights",
                params={"kid_id": "kid_1"},
            ).status_code,
            404,
        )


if __name__ == "__main__":
    unittest.main()
