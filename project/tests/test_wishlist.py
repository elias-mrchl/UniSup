"""Integration tests for student university wishlists."""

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

from project.server import db
from project.server.main import create_server


class WishlistApiTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls._tmpdir = tempfile.TemporaryDirectory()
        cls.db_path = os.path.join(cls._tmpdir.name, "test_wishlist.db")
        cls.server = create_server(host="127.0.0.1", port=0, db_path=cls.db_path)
        host, port = cls.server.server_address
        cls.base_url = f"http://{host}:{port}"
        cls.thread = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()

        with db.get_connection(cls.db_path) as conn:
            cat_id = int(
                conn.execute("SELECT id FROM university_categories WHERE code = 'public_university'").fetchone()["id"]
            )
            conn.execute(
                """
                INSERT INTO universities (slug, name_en, name_fr, country_code, city, category_id, is_public, tuition_annual_eur)
                VALUES ('univ-lille-test', 'University of Lille', 'Université de Lille', 'FR', 'Lille', ?, 1, 170)
                """,
                (cat_id,),
            )
            conn.execute(
                """
                INSERT INTO universities (slug, name_en, name_fr, country_code, city, category_id, is_public, tuition_annual_eur)
                VALUES ('isen-lille-test', 'ISEN Lille', 'ISEN Lille', 'FR', 'Lille', ?, 0, 7500)
                """,
                (cat_id,),
            )
            conn.commit()
            rows = conn.execute("SELECT id, slug FROM universities ORDER BY id ASC").fetchall()
            cls.uni_ids = [int(r["id"]) for r in rows]

    @classmethod
    def tearDownClass(cls) -> None:
        cls.server.shutdown()
        cls.server.server_close()
        cls.thread.join(timeout=5)
        cls._tmpdir.cleanup()

    def _req(self, path: str, method: str = "GET", body=None, token: str = None):
        headers = {}
        data = None
        if body is not None:
            data = json.dumps(body).encode("utf-8")
            headers["Content-Type"] = "application/json"
        if token:
            headers["Authorization"] = f"Bearer {token}"
        req = Request(f"{self.base_url}{path}", data=data, headers=headers, method=method)
        try:
            with urlopen(req) as resp:
                raw = resp.read().decode("utf-8")
                ct = resp.headers.get("Content-Type", "")
                parsed = json.loads(raw) if "application/json" in ct else raw
                return resp.status, parsed
        except HTTPError as err:
            try:
                raw = err.read().decode("utf-8")
                return err.code, json.loads(raw) if raw else {}
            finally:
                err.close()

    def _register(self, email: str) -> str:
        status, data = self._req(
            "/api/auth/register",
            method="POST",
            body={"email": email, "password": secrets.token_urlsafe(12), "full_name": "Student"},
        )
        self.assertEqual(status, 201)
        return data["token"]

    def test_anonymous_cannot_access_wishlist_endpoints(self) -> None:
        for method, path, body in (
            ("GET", "/api/wishlist", None),
            ("POST", "/api/wishlist", {"university_id": self.uni_ids[0]}),
            ("POST", "/api/wishlist/merge", {"university_ids": [self.uni_ids[0]]}),
            ("DELETE", f"/api/wishlist/{self.uni_ids[0]}", None),
        ):
            status, _ = self._req(path, method=method, body=body)
            self.assertEqual(status, 401)

    def test_add_list_localize_and_remove(self) -> None:
        token = self._register("alice@example.com")
        u1, u2 = self.uni_ids[0], self.uni_ids[1]

        status, empty = self._req("/api/wishlist", token=token)
        self.assertEqual(status, 200)
        self.assertEqual(empty["wishlist"], [])
        self.assertEqual(empty["ids"], [])

        status, added = self._req("/api/wishlist", method="POST", body={"university_id": u1}, token=token)
        self.assertEqual(status, 200)
        self.assertTrue(added["saved"])
        self.assertEqual(added["ids"], [u1])

        # Idempotent add
        status, added_again = self._req("/api/wishlist", method="POST", body={"university_id": u1}, token=token)
        self.assertEqual(status, 200)
        self.assertEqual(added_again["ids"], [u1])

        status, _ = self._req("/api/wishlist", method="POST", body={"university_id": u2}, token=token)
        self.assertEqual(status, 200)

        status, fr_list = self._req("/api/wishlist?lang=fr", token=token)
        self.assertEqual(status, 200)
        names_fr = {u["id"]: u["name"] for u in fr_list["wishlist"]}
        self.assertEqual(names_fr[u1], "Université de Lille")
        self.assertEqual(names_fr[u2], "ISEN Lille")

        status, removed = self._req(f"/api/wishlist/{u1}", method="DELETE", token=token)
        self.assertEqual(status, 200)
        self.assertFalse(removed["saved"])
        self.assertEqual(removed["ids"], [u2])

    def test_validation_and_user_isolation(self) -> None:
        token_a = self._register("bob@example.com")
        token_b = self._register("carol@example.com")
        u1 = self.uni_ids[0]

        for bad in (None, "abc", 0, -5, True):
            status, _ = self._req("/api/wishlist", method="POST", body={"university_id": bad}, token=token_a)
            self.assertEqual(status, 400)

        status, _ = self._req("/api/wishlist", method="POST", body={"university_id": 9999999}, token=token_a)
        self.assertEqual(status, 404)

        status, _ = self._req("/api/wishlist/notanid", method="DELETE", token=token_a)
        self.assertEqual(status, 404)

        self._req("/api/wishlist", method="POST", body={"university_id": u1}, token=token_a)
        status, list_b = self._req("/api/wishlist", token=token_b)
        self.assertEqual(status, 200)
        self.assertEqual(list_b["ids"], [])

    def test_merge_filters_invalid_and_deduplicates(self) -> None:
        token = self._register("dave@example.com")
        u1, u2 = self.uni_ids[0], self.uni_ids[1]

        status, _ = self._req("/api/wishlist/merge", method="POST", body={"university_ids": "bad"}, token=token)
        self.assertEqual(status, 400)

        status, merged = self._req(
            "/api/wishlist/merge",
            method="POST",
            body={"university_ids": [u1, u1, 9999999, "bad", u2]},
            token=token,
        )
        self.assertEqual(status, 200)
        self.assertEqual(set(merged["ids"]), {u1, u2})
        self.assertEqual(len(merged["wishlist"]), 2)

    def test_wishlist_spa_route_and_frontend_hooks(self) -> None:
        status, html = self._req("/wishlist")
        self.assertEqual(status, 200)
        self.assertIn('id="drawer-wishlist-link"', html)
        self.assertIn('id="drawer-wishlist-badge"', html)
        self.assertIn('data-i18n="nav_wishlist"', html)


if __name__ == "__main__":
    unittest.main()

