"""Integration and authorization tests for the UniSup admin mode endpoints."""

import json
import os
from pathlib import Path
import secrets
import sys
import tempfile
import threading
import unittest
from urllib.error import HTTPError
from urllib.request import Request, urlopen

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from project.server import admin_service, db
from project.server.main import create_server

_ADMIN_PW = secrets.token_urlsafe(12)
_STUDENT_PW = secrets.token_urlsafe(12)


class AdminApiTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls._tmpdir = tempfile.TemporaryDirectory()
        cls.db_path = os.path.join(cls._tmpdir.name, "test_admin.db")
        cls.server = create_server(host="127.0.0.1", port=0, db_path=cls.db_path, seed_universities=False)
        host, port = cls.server.server_address
        cls.base_url = f"http://{host}:{port}"
        cls.thread = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()

        with db.get_connection(cls.db_path) as conn:
            admin_info = admin_service.ensure_admin_user(conn, "admin@unisup.eu", _ADMIN_PW, "Site Admin")
            cls.admin_id = admin_info["id"]

        _, login_admin = cls._req("POST", "/api/auth/login", {"email": "admin@unisup.eu", "password": _ADMIN_PW})
        cls.admin_token = login_admin["token"]

        _, reg_student = cls._req(
            "POST",
            "/api/auth/register",
            {"email": "student@unisup.eu", "password": _STUDENT_PW, "full_name": "Student User"},
        )
        cls.student_token = reg_student["token"]
        cls.student_id = reg_student["user"]["id"]

    @classmethod
    def tearDownClass(cls) -> None:
        cls.server.shutdown()
        cls.server.server_close()
        cls.thread.join(timeout=5)
        cls._tmpdir.cleanup()

    @classmethod
    def _req(cls, method: str, path: str, data=None, token: str | None = None):
        headers = {"Content-Type": "application/json"}
        if token:
            headers["Authorization"] = f"Bearer {token}"
        raw = json.dumps(data).encode("utf-8") if data is not None else None
        req = Request(f"{cls.base_url}{path}", data=raw, headers=headers, method=method)
        try:
            with urlopen(req, timeout=10) as resp:
                return resp.status, json.loads(resp.read().decode("utf-8"))
        except HTTPError as err:
            return err.code, json.loads(err.read().decode("utf-8"))

    def test_admin_endpoints_reject_anon_and_student(self) -> None:
        for method, path, body in (
            ("GET", "/api/admin/stats", None),
            ("GET", "/api/admin/users", None),
            ("PATCH", f"/api/admin/users/{self.student_id}", {"role": "admin"}),
            ("DELETE", "/api/universities/999", None),
        ):
            status_anon, _ = self._req(method, path, body)
            self.assertEqual(status_anon, 401, f"Expected 401 for anon {method} {path}")

            status_student, _ = self._req(method, path, body, token=self.student_token)
            self.assertEqual(status_student, 403, f"Expected 403 for student {method} {path}")

    def test_admin_stats_and_user_role_management(self) -> None:
        status, stats = self._req("GET", "/api/admin/stats", token=self.admin_token)
        self.assertEqual(status, 200)
        self.assertGreaterEqual(stats["users_total"], 2)
        self.assertGreaterEqual(stats["admins_count"], 1)

        status, users_res = self._req("GET", "/api/admin/users?q=student@unisup.eu", token=self.admin_token)
        self.assertEqual(status, 200)
        self.assertEqual(len(users_res["users"]), 1)
        self.assertNotIn("password_hash", users_res["users"][0])

        # Promote student -> admin -> student
        status, promoted = self._req(
            "PATCH", f"/api/admin/users/{self.student_id}", {"role": "admin"}, token=self.admin_token
        )
        self.assertEqual(status, 200)
        self.assertEqual(promoted["user"]["role"], "admin")

        status, demoted = self._req(
            "PATCH", f"/api/admin/users/{self.student_id}", {"role": "student"}, token=self.admin_token
        )
        self.assertEqual(status, 200)
        self.assertEqual(demoted["user"]["role"], "student")

        # Self-demotion must be rejected
        status, _ = self._req(
            "PATCH", f"/api/admin/users/{self.admin_id}", {"role": "student"}, token=self.admin_token
        )
        self.assertEqual(status, 400)

    def test_admin_create_and_delete_university(self) -> None:
        status, created = self._req(
            "POST",
            "/api/universities",
            {
                "slug": "test-admin-uni",
                "name_en": "Test Admin Uni",
                "name_fr": "Université Test Admin",
                "city": "Lyon",
                "country_code": "FR",
                "category_code": "public_university",
                "tuition_annual_eur": 170,
                "acceptance_rate": 60,
                "min_grade": 12,
            },
            token=self.admin_token,
        )
        self.assertEqual(status, 201)
        uni_id = created["university"]["id"]

        status, deleted = self._req("DELETE", f"/api/universities/{uni_id}", token=self.admin_token)
        self.assertEqual(status, 200)
        self.assertTrue(deleted["deleted"])


if __name__ == "__main__":
    unittest.main()
