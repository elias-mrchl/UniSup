"""Tests for the forbidden_words database table and username moderation."""

from pathlib import Path
import secrets
import sys
import tempfile
import unittest

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from project.server import auth, db, forbidden_words


class ForbiddenWordsTest(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.db_path = str(Path(self._tmp.name) / "test.db")
        db.init_db(self.db_path, seed_universities=False)

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def test_table_seeded_on_init(self) -> None:
        with db.get_connection(self.db_path) as conn:
            words = forbidden_words.list_forbidden_words(conn)
            self.assertGreater(len(words), 40)
            categories = {w["category"] for w in words}
            self.assertIn("profanity", categories)
            self.assertIn("reserved", categories)

    def test_clean_names_allowed_without_false_positives(self) -> None:
        clean_names = [
            "",
            "Marie Curie",
            "Jean-François Éléonore",
            "Michelle Dupont",
            "Constantin Vasseur",
            "Cassandre",
            "Lucie",
            "Charles Dickens",
            "Tito",
            "Baptiste",
        ]
        with db.get_connection(self.db_path) as conn:
            for name in clean_names:
                self.assertIsNone(forbidden_words.find_forbidden_word(conn, name), name)

    def test_profanity_and_reserved_words_blocked(self) -> None:
        bad_names = [
            "Jean Merde",
            "Connard",
            "bâtard",
            "ENCULÉ",
            "fuck",
            "Bullshit User",
            "Admin",
            "Super Administrator",
            "Support UniSup",
            "root",
        ]
        with db.get_connection(self.db_path) as conn:
            for name in bad_names:
                self.assertIsNotNone(forbidden_words.find_forbidden_word(conn, name), name)

    def test_obfuscated_bypasses_blocked(self) -> None:
        bypasses = [
            "m3rd3",
            "4dm1n",
            "sh1t",
            "c0nnard",
            "f.u.c.k",
            "a d m i n",
            "m-e-r-d-e",
            "merde123",
            "admin99",
            "$h1t",
        ]
        with db.get_connection(self.db_path) as conn:
            for name in bypasses:
                self.assertIsNotNone(forbidden_words.find_forbidden_word(conn, name), name)

    def test_add_and_remove_word_in_db(self) -> None:
        with db.get_connection(self.db_path) as conn:
            self.assertIsNone(forbidden_words.find_forbidden_word(conn, "Zorglub"))
            self.assertTrue(forbidden_words.add_forbidden_word(conn, "Zorglub", "spam"))
            self.assertFalse(forbidden_words.add_forbidden_word(conn, "zorglub", "spam"))
            self.assertEqual(forbidden_words.find_forbidden_word(conn, "Jean Zorglub"), "zorglub")
            self.assertTrue(forbidden_words.remove_forbidden_word(conn, "Zorglub"))
            self.assertIsNone(forbidden_words.find_forbidden_word(conn, "Jean Zorglub"))

    def test_register_and_update_profile_reject_forbidden_username(self) -> None:
        pw = secrets.token_urlsafe(12)
        with db.get_connection(self.db_path) as conn:
            status, body = auth.register_user(
                conn,
                {
                    "email": "bad@example.com",
                    "password": pw,
                    "full_name": "Jean Merde",
                },
                "fr",
            )
            self.assertEqual(status, 400)
            self.assertIn("interdit", body["error"].lower())

            status, body = auth.register_user(
                conn,
                {
                    "email": "good@example.com",
                    "password": pw,
                    "full_name": "Claire Martin",
                },
                "fr",
            )
            self.assertEqual(status, 201)
            user_id = body["user"]["id"]

            status, body = auth.update_profile(
                conn,
                user_id,
                {"full_name": "Admin"},
                "en",
            )
            self.assertEqual(status, 400)
            self.assertIn("forbidden", body["error"].lower())

            status, body = auth.update_profile(
                conn,
                user_id,
                {"full_name": "Claire Dupont"},
                "en",
            )
            self.assertEqual(status, 200)
            self.assertEqual(body["user"]["full_name"], "Claire Dupont")


if __name__ == "__main__":
    unittest.main()
