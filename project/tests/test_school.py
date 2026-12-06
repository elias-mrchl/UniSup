"""School accounts: applications, the school's applicant list and student-school messaging."""

import json
import os
from pathlib import Path
import secrets
import sqlite3
import sys
import tempfile
import threading
import unittest
from unittest import mock
from urllib.error import HTTPError
from urllib.request import Request, urlopen

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from project.server import config, db, messaging_service, school_demo, school_service, seed_data
from project.server.main import create_server

_TEST_STUDENT_PW = secrets.token_urlsafe(12)
_TEST_SCHOOL_PW = secrets.token_urlsafe(12)


class SchoolTestCase(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls._tmp = tempfile.TemporaryDirectory()
        cls.db_path = os.path.join(cls._tmp.name, "school.db")
        cls.server = create_server(host="127.0.0.1", port=0, db_path=cls.db_path)
        with db.get_connection(cls.db_path) as conn:
            seed_data.seed_demo_universities(conn)
            conn.commit()
            ids = {r["slug"]: r["id"] for r in conn.execute("SELECT id, slug FROM universities")}
        cls.munich, cls.delft, cls.leuven = ids["tu-munich"], ids["tu-delft"], ids["ku-leuven"]
        host, port = cls.server.server_address
        cls.base_url = f"http://{host}:{port}"
        cls.thread = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()
        cls.counter = 0

    @classmethod
    def tearDownClass(cls) -> None:
        cls.server.shutdown()
        cls.server.server_close()
        cls.thread.join(timeout=5)
        cls._tmp.cleanup()

    # ---- helpers ----------------------------------------------------------------------------
    def req(self, path, method="GET", body=None, token=None):
        headers = {"Content-Type": "application/json"} if body is not None else {}
        if token:
            headers["Authorization"] = f"Bearer {token}"
        data = json.dumps(body).encode() if body is not None else None
        try:
            with urlopen(Request(self.base_url + path, data=data, headers=headers, method=method)) as resp:
                return resp.status, json.loads(resp.read().decode() or "{}")
        except HTTPError as err:
            try:
                return err.code, json.loads(err.read().decode() or "{}")
            finally:
                err.close()

    def new_email(self, prefix):
        type(self).counter += 1
        return f"{prefix}{self.counter}@test.example"

    def student(self, name="Test Student", **extra):
        body = {"email": self.new_email("stu"), "password": _TEST_STUDENT_PW, "full_name": name, **extra}
        status, res = self.req("/api/auth/register", "POST", body)
        self.assertEqual(status, 201, res)
        return res["token"], res["user"]

    def school(self, university_id):
        email, password = self.new_email("school"), _TEST_SCHOOL_PW
        with db.get_connection(self.db_path) as conn:
            status, res = school_service.create_school_account(conn, email, password, university_id, "Admissions", "en")
        self.assertEqual(status, 201, res)
        status, login = self.req("/api/auth/login", "POST", {"email": email, "password": password})
        self.assertEqual(status, 200, login)
        return login["token"], login["user"]

    def apply(self, token, university_id, **extra):
        return self.req("/api/applications", "POST", {"university_id": university_id, "share_profile": True, **extra}, token)


class AccountsAndApplicationsTest(SchoolTestCase):
    def test_roles_cannot_be_self_assigned(self) -> None:
        _, user = self.student(role="admin", university_id=self.munich)
        self.assertEqual(user["role"], "student")
        self.assertIsNone(user["university_id"])

    def test_only_admins_create_school_accounts(self) -> None:
        student_token, _ = self.student()
        payload = {"email": self.new_email("dean"), "password": _TEST_SCHOOL_PW, "university_id": self.delft}
        self.assertEqual(self.req("/api/admin/schools", "POST", payload)[0], 401)
        self.assertEqual(self.req("/api/admin/schools", "POST", payload, student_token)[0], 403)

        admin_token, admin = self.student()
        with db.get_connection(self.db_path) as conn:
            conn.execute("UPDATE users SET role = 'admin' WHERE id = ?", (admin["id"],))
            conn.commit()
        status, res = self.req("/api/admin/schools", "POST", payload, admin_token)
        self.assertEqual((status, res["school_account"]["university_id"]), (201, self.delft))
        self.assertEqual(self.req("/api/admin/schools", "POST", payload, admin_token)[0], 409)
        self.assertEqual(self.req("/api/admin/schools", "POST", {**payload, "email": self.new_email("x"), "university_id": 999999}, admin_token)[0], 404)
        self.assertEqual(self.req("/api/admin/schools", "POST", {**payload, "email": self.new_email("y"), "password": "123"}, admin_token)[0], 400)
        short = {**payload, "email": self.new_email("z"), "password": "only8chr"}
        self.assertEqual(self.req("/api/admin/schools", "POST", short, admin_token)[0], 400)

    def admin(self):
        token, user = self.student()
        with db.get_connection(self.db_path) as conn:
            conn.execute("UPDATE users SET role = 'admin' WHERE id = ?", (user["id"],))
            conn.commit()
        return token, user

    def test_admin_lists_school_accounts_without_credentials(self) -> None:
        admin_token, _ = self.admin()
        email = self.new_email("listed")
        payload = {"email": email, "password": _TEST_SCHOOL_PW, "university_id": self.leuven, "full_name": "Registrar"}
        self.assertEqual(self.req("/api/admin/schools", "POST", payload, admin_token)[0], 201)

        student_token, _ = self.student()
        self.assertEqual(self.req("/api/admin/schools", token=student_token)[0], 403)
        self.assertEqual(self.req("/api/admin/schools")[0], 401)

        status, res = self.req("/api/admin/schools?q=leuven", token=admin_token)
        self.assertEqual(status, 200)
        mine = next(a for a in res["school_accounts"] if a["email"] == email)
        self.assertEqual((mine["university"]["id"], mine["full_name"]), (self.leuven, "Registrar"))
        self.assertNotIn("password", json.dumps(res).lower())
        _, none = self.req("/api/admin/schools?q=zzzznothing", token=admin_token)
        self.assertEqual((none["school_accounts"], none["total_count"]), ([], 0))

    def test_roles_cannot_be_used_to_make_or_alter_school_accounts(self) -> None:
        admin_token, _ = self.admin()
        _, other = self.student()
        status, _ = self.req(f"/api/admin/users/{other['id']}", "PATCH", {"role": "school"}, admin_token)
        self.assertEqual(status, 400)
        _, school = self.school(self.munich)
        status, _ = self.req(f"/api/admin/users/{school['id']}", "PATCH", {"role": "admin"}, admin_token)
        self.assertEqual(status, 403)
        with db.get_connection(self.db_path) as conn:
            self.assertEqual(conn.execute("SELECT role FROM users WHERE id = ?", (school["id"],)).fetchone()[0], "school")
        _, users = self.req("/api/admin/users?limit=100", token=admin_token)
        listed = next(u for u in users["users"] if u["id"] == school["id"])
        self.assertEqual((listed["role"], listed["university_id"]), ("school", self.munich))

    def test_applying_needs_explicit_consent(self) -> None:
        token, _ = self.student()
        for consent in (None, False, "true", 1):
            body = {"university_id": self.munich}
            if consent is not None:
                body["share_profile"] = consent
            self.assertEqual(self.req("/api/applications", "POST", body, token)[0], 400, consent)
        self.assertEqual(self.req("/api/applications", "POST", {"university_id": True, "share_profile": True}, token)[0], 400)
        self.assertEqual(self.apply(token, 999999)[0], 404)

        status, res = self.apply(token, self.munich, program="B.Sc. Informatics")
        self.assertEqual((status, res["application"]["status"]), (201, "applied"))
        again_status, again = self.apply(token, self.munich)
        self.assertEqual((again_status, again["application"]["id"]), (200, res["application"]["id"]))

    def test_schools_and_anonymous_visitors_cannot_apply(self) -> None:
        school_token, _ = self.school(self.munich)
        self.assertEqual(self.apply(school_token, self.munich)[0], 403)
        self.assertEqual(self.req("/api/applications", "POST", {"university_id": self.munich, "share_profile": True})[0], 401)

    def test_my_applications_and_withdrawal(self) -> None:
        token, _ = self.student()
        other_token, _ = self.student()
        _, res = self.apply(token, self.delft)
        app_id = res["application"]["id"]
        self.assertIsInstance(res["application"]["school_available"], bool)

        status, mine = self.req("/api/applications/mine", token=token)
        self.assertEqual([a["id"] for a in mine["applications"]], [app_id])
        self.assertEqual(self.req(f"/api/applications/{app_id}/withdraw", "POST", {}, other_token)[0], 404)
        status, done = self.req(f"/api/applications/{app_id}/withdraw", "POST", {}, token)
        self.assertEqual((status, done["application"]["status"]), (200, "withdrawn"))
        status, back = self.apply(token, self.delft)
        self.assertEqual((status, back["application"]["status"]), (200, "applied"))

    def test_university_detail_tells_whether_a_school_is_on_unisup(self) -> None:
        self.school(self.leuven)
        _, with_school = self.req(f"/api/universities/{self.leuven}")
        self.assertTrue(with_school["university"]["school_available"])
        with db.get_connection(self.db_path) as conn:
            bare = conn.execute("SELECT id FROM universities WHERE id NOT IN (SELECT university_id FROM users WHERE university_id IS NOT NULL) LIMIT 1").fetchone()
        _, without = self.req(f"/api/universities/{bare['id']}")
        self.assertFalse(without["university"]["school_available"])


class SchoolSpaceTest(SchoolTestCase):
    def test_roster_is_limited_to_the_schools_own_university_and_hides_emails(self) -> None:
        a_token, _ = self.student("Zoë Dupont", home_country="France", home_city="Lille")
        b_token, _ = self.student("Ben Carter")
        c_token, _ = self.student("Carla Nunez")
        self.apply(a_token, self.munich)
        self.apply(b_token, self.munich)
        self.apply(c_token, self.delft)
        munich_token, _ = self.school(self.munich)
        delft_token, _ = self.school(self.delft)

        _, roster = self.req("/api/school/students", token=munich_token)
        names = {s["name"] for s in roster["students"]}
        self.assertTrue({"Zoë Dupont", "Ben Carter"} <= names)
        self.assertNotIn("Carla Nunez", names)
        self.assertNotIn("email", json.dumps(roster))
        _, theirs = self.req("/api/school/students", token=delft_token)
        self.assertIn("Carla Nunez", {s["name"] for s in theirs["students"]})
        self.assertNotIn("Ben Carter", {s["name"] for s in theirs["students"]})

        _, found = self.req("/api/school/students?q=zoe", token=munich_token)
        self.assertEqual([s["name"] for s in found["students"]], ["Zoë Dupont"])
        self.assertEqual(found["total_count"], 1)
        _, none = self.req("/api/school/students?status=accepted&q=zoe", token=munich_token)
        self.assertEqual(none["students"], [])
        self.assertEqual(self.req("/api/school/students?status=bogus", token=munich_token)[0], 400)

    def test_students_and_visitors_cannot_use_the_school_space(self) -> None:
        token, _ = self.student()
        for path in ("/api/school/overview", "/api/school/students"):
            self.assertEqual(self.req(path, token=token)[0], 403, path)
            self.assertEqual(self.req(path)[0], 401, path)

    def test_profile_is_shared_only_while_the_application_stands(self) -> None:
        token, user = self.student("Ana Silva", grade_avg=15.5, budget_max_eur=2000, home_country="PT", home_city="Porto")
        self.req("/api/preferences", "PUT", {
            "onboarding_answers": {"fields": ["cs_ai"], "diplomas": ["Licence"], "housing_prefs": ["dorms"], "aid_options": ["need_aid"]},
        }, token)
        _, applied = self.apply(token, self.munich)
        app_id = applied["application"]["id"]
        munich_token, _ = self.school(self.munich)
        delft_token, _ = self.school(self.delft)

        status, res = self.req(f"/api/school/students/{app_id}", token=munich_token)
        self.assertEqual(status, 200)
        profile = res["student"]
        self.assertEqual((profile["name"], profile["grade_avg"], profile["home_city"]), ("Ana Silva", 15.5, "Porto"))
        self.assertEqual(profile["answers"]["fields"], ["cs_ai"])
        self.assertNotIn("housing_prefs", profile["answers"])
        self.assertNotIn("aid_options", profile["answers"])
        self.assertIn("match_score", profile["fit"])

        self.assertEqual(self.req(f"/api/school/students/{app_id}", token=delft_token)[0], 404)
        self.req(f"/api/applications/{app_id}/withdraw", "POST", {}, token)
        self.assertEqual(self.req(f"/api/school/students/{app_id}", token=munich_token)[0], 404)
        _, roster = self.req("/api/school/students", token=munich_token)
        self.assertNotIn("Ana Silva", {s["name"] for s in roster["students"]})

    def test_school_sets_application_status_for_its_own_applicants_only(self) -> None:
        token, _ = self.student()
        _, applied = self.apply(token, self.munich)
        app_id = applied["application"]["id"]
        munich_token, _ = self.school(self.munich)
        delft_token, _ = self.school(self.delft)

        self.assertEqual(self.req(f"/api/school/students/{app_id}", "PUT", {"status": "accepted"}, delft_token)[0], 404)
        self.assertEqual(self.req(f"/api/school/students/{app_id}", "PUT", {"status": "withdrawn"}, munich_token)[0], 400)
        self.assertEqual(self.req(f"/api/school/students/{app_id}", "PUT", {"status": "maybe"}, munich_token)[0], 400)
        status, res = self.req(f"/api/school/students/{app_id}", "PUT", {"status": "accepted"}, munich_token)
        self.assertEqual((status, res["status"]), (200, "accepted"))
        _, mine = self.req("/api/applications/mine", token=token)
        self.assertEqual(mine["applications"][0]["status"], "accepted")

        self.req(f"/api/applications/{app_id}/withdraw", "POST", {}, token)
        self.assertEqual(self.req(f"/api/school/students/{app_id}", "PUT", {"status": "applied"}, munich_token)[0], 404)

    def test_overview_counts_statuses_and_unread_messages(self) -> None:
        munich_token, _ = self.school(self.munich)
        _, before = self.req("/api/school/overview", token=munich_token)
        token, _ = self.student()
        _, applied = self.apply(token, self.munich)
        self.req("/api/messages", "POST", {"university_id": self.munich, "body": "hello"}, token)
        _, after = self.req("/api/school/overview", token=munich_token)
        self.assertEqual(after["counts"]["applied"], before["counts"]["applied"] + 1)
        self.assertEqual(after["unread_messages"], before["unread_messages"] + 1)
        self.assertEqual(after["university"]["id"], self.munich)


class MessagingTest(SchoolTestCase):
    def test_conversation_round_trip_with_unread_tracking(self) -> None:
        token, _ = self.student("Luca Bianchi")
        school_token, _ = self.school(self.munich)

        status, started = self.req("/api/messages", "POST", {"university_id": self.munich, "body": "Is German required?"}, token)
        self.assertEqual(status, 201)
        thread_id = started["thread_id"]
        self.assertEqual(self.req("/api/messages/unread", token=school_token)[1]["unread"] >= 1, True)

        _, inbox = self.req("/api/messages/threads", token=school_token)
        entry = next(t for t in inbox["threads"] if t["id"] == thread_id)
        self.assertEqual((entry["with"], entry["unread"], entry["last_from_me"]), ("Luca Bianchi", 1, False))

        status, opened = self.req(f"/api/messages/threads/{thread_id}", token=school_token)
        self.assertEqual(status, 200)
        self.assertEqual([m["body"] for m in opened["messages"]], ["Is German required?"])
        self.assertFalse(opened["messages"][0]["mine"])
        self.assertTrue(opened["thread"]["can_write"])
        _, inbox = self.req("/api/messages/threads", token=school_token)
        self.assertEqual(next(t for t in inbox["threads"] if t["id"] == thread_id)["unread"], 0)

        status, _ = self.req(f"/api/messages/threads/{thread_id}/messages", "POST", {"body": "English is enough."}, school_token)
        self.assertEqual(status, 201)
        _, student_inbox = self.req("/api/messages/threads", token=token)
        self.assertEqual((student_inbox["threads"][0]["unread"], student_inbox["threads"][0]["last_message"]), (1, "English is enough."))
        _, convo = self.req(f"/api/messages/threads/{thread_id}", token=token)
        self.assertEqual([(m["mine"], m["body"]) for m in convo["messages"]], [(True, "Is German required?"), (False, "English is enough.")])
        self.assertEqual(self.req("/api/messages/unread", token=token)[1]["unread"], 0)

    def test_student_cannot_write_to_a_university_without_a_school_account(self) -> None:
        token, _ = self.student()
        with db.get_connection(self.db_path) as conn:
            bare = conn.execute("SELECT id FROM universities WHERE id NOT IN (SELECT university_id FROM users WHERE university_id IS NOT NULL) LIMIT 1").fetchone()
        self.assertEqual(self.req("/api/messages", "POST", {"university_id": bare["id"], "body": "hi"}, token)[0], 409)
        self.assertEqual(self.req("/api/messages", "POST", {"university_id": 999999, "body": "hi"}, token)[0], 404)

    def test_school_only_writes_to_applicants_or_students_who_wrote_first(self) -> None:
        school_token, _ = self.school(self.munich)
        stranger_token, stranger = self.student()
        applicant_token, applicant = self.student()
        self.apply(applicant_token, self.munich)

        status, _ = self.req("/api/messages", "POST", {"student_id": stranger["id"], "body": "hello"}, school_token)
        self.assertEqual(status, 403)
        status, started = self.req("/api/messages", "POST", {"student_id": applicant["id"], "body": "Welcome!"}, school_token)
        self.assertEqual(status, 201)
        _, convo = self.req(f"/api/messages/threads/{started['thread_id']}", token=applicant_token)
        self.assertEqual(convo["messages"][0]["body"], "Welcome!")
        self.assertEqual(self.req("/api/messages", "POST", {"student_id": 999999, "body": "x"}, school_token)[0], 404)

    def test_threads_are_private_to_their_student_and_university(self) -> None:
        token, _ = self.student()
        school_token, _ = self.school(self.munich)
        other_student, _ = self.student()
        other_school, _ = self.school(self.delft)
        _, started = self.req("/api/messages", "POST", {"university_id": self.munich, "body": "private"}, token)
        path = f"/api/messages/threads/{started['thread_id']}"
        for outsider in (other_student, other_school):
            self.assertEqual(self.req(path, token=outsider)[0], 404)
            self.assertEqual(self.req(path + "/messages", "POST", {"body": "intrude"}, outsider)[0], 404)
        self.assertEqual(self.req(path)[0], 401)
        _, other_inbox = self.req("/api/messages/threads", token=other_student)
        self.assertEqual(other_inbox["threads"], [])
        self.assertEqual(self.req(path, token=school_token)[0], 200)

    def test_school_colleagues_share_the_inbox(self) -> None:
        first, _ = self.school(self.munich)
        second, _ = self.school(self.munich)
        token, _ = self.student()
        _, started = self.req("/api/messages", "POST", {"university_id": self.munich, "body": "question"}, token)
        thread_id = started["thread_id"]
        self.req(f"/api/messages/threads/{thread_id}/messages", "POST", {"body": "from the first colleague"}, first)
        _, seen = self.req(f"/api/messages/threads/{thread_id}", token=second)
        self.assertEqual([m["mine"] for m in seen["messages"]], [False, True])
        _, inbox = self.req("/api/messages/threads", token=second)
        self.assertEqual(next(t for t in inbox["threads"] if t["id"] == thread_id)["unread"], 0)

    def test_message_validation(self) -> None:
        token, _ = self.student()
        school_token, _ = self.school(self.munich)
        start = lambda body: self.req("/api/messages", "POST", {"university_id": self.munich, "body": body}, token)[0]
        self.assertEqual(start(""), 400)
        self.assertEqual(start("   \n "), 400)
        self.assertEqual(start(123), 400)
        self.assertEqual(start(None), 400)
        self.assertEqual(start("x" * (messaging_service.MAX_BODY_LEN + 1)), 400)
        self.assertEqual(start("x" * messaging_service.MAX_BODY_LEN), 201)
        html = "<img src=x onerror=alert(1)>"
        _, res = self.req("/api/messages", "POST", {"university_id": self.munich, "body": html}, token)
        _, convo = self.req(f"/api/messages/threads/{res['thread_id']}", token=school_token)
        self.assertEqual(convo["messages"][-1]["body"], html)  # stored verbatim; the page renders it as text

    def test_sending_is_rate_limited(self) -> None:
        token, _ = self.student()
        codes = [
            self.req("/api/messages", "POST", {"university_id": self.munich, "body": f"msg {i}"}, token)[0]
            for i in range(messaging_service.RATE_LIMIT_PER_MINUTE + 3)
        ]
        self.assertEqual(codes[: messaging_service.RATE_LIMIT_PER_MINUTE].count(429), 0)
        self.assertEqual(codes[-1], 429)

    def test_withdrawing_cuts_the_school_off_and_hides_the_name(self) -> None:
        token, _ = self.student("Nora Berg")
        school_token, _ = self.school(self.munich)
        _, applied = self.apply(token, self.munich)
        _, started = self.req("/api/messages", "POST", {"university_id": self.munich, "body": "hello"}, token)
        thread_id = started["thread_id"]
        self.req(f"/api/applications/{applied['application']['id']}/withdraw", "POST", {}, token)

        _, convo = self.req(f"/api/messages/threads/{thread_id}", token=school_token)
        self.assertEqual((convo["thread"]["with"], convo["thread"]["can_write"]), ("—", False))
        self.assertEqual(self.req(f"/api/messages/threads/{thread_id}/messages", "POST", {"body": "still there?"}, school_token)[0], 403)
        self.assertEqual(self.req(f"/api/messages/threads/{thread_id}/messages", "POST", {"body": "I am back"}, token)[0], 201)

    def test_admins_have_no_inbox(self) -> None:
        token, admin = self.student()
        with db.get_connection(self.db_path) as conn:
            conn.execute("UPDATE users SET role = 'admin' WHERE id = ?", (admin["id"],))
            conn.commit()
        self.assertEqual(self.req("/api/messages/threads", token=token)[0], 403)
        self.assertEqual(self.req("/api/messages/unread", token=token)[1]["unread"], 0)


class PagesTest(SchoolTestCase):
    def test_pages_and_assets_are_served(self) -> None:
        for route in ("/school", "/messages"):
            with urlopen(self.base_url + route) as resp:
                self.assertEqual(resp.status, 200)
                html = resp.read().decode()
                self.assertIn("UNISUP", html)
                self.assertIn("/js/school.js", html)
                self.assertIn("/css/school.css", html)
        for asset in ("/js/school.js", "/js/school-i18n.js", "/css/school.css"):
            with urlopen(self.base_url + asset) as resp:
                self.assertEqual(resp.status, 200)


class MigrationAndCliTest(unittest.TestCase):
    def test_old_database_gets_the_school_columns_and_tables(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "old.db")
            conn = sqlite3.connect(path)
            conn.executescript(
                """
                CREATE TABLE users (id INTEGER PRIMARY KEY AUTOINCREMENT, email TEXT UNIQUE NOT NULL,
                    password_hash TEXT NOT NULL, password_salt TEXT NOT NULL, full_name TEXT NOT NULL DEFAULT '',
                    role TEXT NOT NULL DEFAULT 'student', preferred_lang TEXT NOT NULL DEFAULT 'en',
                    grade_avg REAL, budget_max_eur REAL, home_country TEXT DEFAULT '', home_city TEXT DEFAULT '',
                    created_at TEXT NOT NULL DEFAULT (datetime('now')));
                INSERT INTO users (email, password_hash, password_salt) VALUES ('old@test.example', 'x', 'y');
                """
            )
            conn.commit()
            conn.close()
            db.init_db(path)
            with db.get_connection(path) as c:
                cols = {r["name"] for r in c.execute("PRAGMA table_info(users)")}
                tables = {r["name"] for r in c.execute("SELECT name FROM sqlite_master WHERE type = 'table'")}
                self.assertIn("university_id", cols)
                self.assertTrue({"applications", "message_threads", "messages"} <= tables)
                self.assertIsNone(c.execute("SELECT university_id FROM users").fetchone()[0])

    def test_demo_command_only_fills_universities_that_already_have_a_school_account(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "demo.db")
            with mock.patch.object(config, "DB_PATH", path):
                self.assertEqual(school_demo.main(["--university", "tu-munich"]), 1)  # no school account yet
                self.assertEqual(school_demo.main(["--university", "nowhere"]), 1)
                with db.get_connection(path) as conn:
                    self.assertEqual(conn.execute("SELECT COUNT(*) FROM users WHERE role = 'school'").fetchone()[0], 0)
                    uni = conn.execute("SELECT id FROM universities WHERE slug = 'tu-munich'").fetchone()
                    status, _ = school_service.create_school_account(conn, "dean@tum.example", "schoolpass1", uni["id"], "", "en")
                    self.assertEqual(status, 201)
                self.assertEqual(school_demo.main(["--university", "tu-munich"]), 0)
            with db.get_connection(path) as conn:
                self.assertEqual(conn.execute("SELECT COUNT(*) FROM applications").fetchone()[0], len(school_demo.DEMO_STUDENTS))
                self.assertEqual(conn.execute("SELECT COUNT(*) FROM users WHERE role = 'school'").fetchone()[0], 1)


if __name__ == "__main__":
    unittest.main()
