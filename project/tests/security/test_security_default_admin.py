"""Security proof tests for hardcoded default administrator credentials."""

import os
from pathlib import Path
import secrets
import sys
import tempfile
import unittest

REPO_ROOT = Path(__file__).resolve().parents[3]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from project.server import admin_service, db


class DefaultAdminSecurityProof(unittest.TestCase):
    def test_security_production_startup_does_not_seed_hardcoded_admin(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            db_path = os.path.join(tmpdir, "prod_startup.db")
            db.init_db(db_path, seed_universities=True)
            with db.get_connection(db_path) as conn:
                row = conn.execute(
                    "SELECT id, email, role, password_hash FROM users WHERE email = ?",
                    (admin_service.DEFAULT_ADMIN_EMAIL,),
                ).fetchone()
            self.assertIsNone(
                row,
                "Production startup (seed_universities=True) must not seed a hardcoded default admin account",
            )

    def test_explicit_admin_provisioning_still_works(self) -> None:
        admin_pw = secrets.token_urlsafe(14)
        with tempfile.TemporaryDirectory() as tmpdir:
            db_path = os.path.join(tmpdir, "explicit_admin.db")
            db.init_db(db_path, seed_universities=True)
            with db.get_connection(db_path) as conn:
                info = admin_service.ensure_admin_user(conn, "ops@example.edu", admin_pw)
                row = conn.execute(
                    "SELECT email, role FROM users WHERE id = ?",
                    (info["id"],),
                ).fetchone()
            self.assertIsNotNone(row)
            self.assertEqual(row["email"], "ops@example.edu")
            self.assertEqual(row["role"], "admin")

    def test_promoting_existing_user_resets_password_and_revokes_tokens(self) -> None:
        from project.server import auth

        old_pw = secrets.token_urlsafe(14)
        new_pw = secrets.token_urlsafe(14)
        with tempfile.TemporaryDirectory() as tmpdir:
            db_path = os.path.join(tmpdir, "promote_admin.db")
            db.init_db(db_path, seed_universities=False)
            with db.get_connection(db_path) as conn:
                status, reg = auth.register_user(
                    conn,
                    {"email": "ops@example.edu", "password": old_pw},
                    "en",
                )
                self.assertEqual(status, 201)
                old_token = reg["token"]
                admin_service.ensure_admin_user(conn, "ops@example.edu", new_pw)
                self.assertIsNone(auth.get_user_by_token(conn, old_token))
                old_login_status, _ = auth.login_user(
                    conn,
                    {"email": "ops@example.edu", "password": old_pw},
                    "en",
                )
                self.assertEqual(old_login_status, 401)
                new_login_status, _ = auth.login_user(
                    conn,
                    {"email": "ops@example.edu", "password": new_pw},
                    "en",
                )
                self.assertEqual(new_login_status, 200)


if __name__ == "__main__":
    unittest.main()
