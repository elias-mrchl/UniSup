"""End-to-end integration tests for the UniSup Python server + SQLite + C engine."""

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

from project.server.main import create_server

_ALICE_PW = secrets.token_urlsafe(12)
_BOB_PW = secrets.token_urlsafe(12)
_BOB_NEW_PW = secrets.token_urlsafe(12)
_OTHER_PW = secrets.token_urlsafe(12)


class UniSupApiTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls._tmpdir = tempfile.TemporaryDirectory()
        cls.db_path = os.path.join(cls._tmpdir.name, "test_unisup.db")
        cls.server = create_server(host="127.0.0.1", port=0, db_path=cls.db_path)
        host, port = cls.server.server_address
        cls.base_url = f"http://{host}:{port}"
        cls.thread = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()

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

    def test_01_health_and_static(self) -> None:
        status, data = self._req("/api/health")
        self.assertEqual(status, 200)
        self.assertEqual(data["status"], "ok")
        self.assertTrue(data["c_engine_loaded"])

        status, html = self._req("/")
        self.assertEqual(status, 200)
        self.assertIn("UNISUP", html)
        self.assertNotIn('id="lang-select"', html)
        self.assertIn('id="drawer-theme-light"', html)
        self.assertIn('id="drawer-theme-dark"', html)
        self.assertIn('id="drawer-lang-slot"', html)
        # The header only holds the brand and the menu; pages are listed in the menu.
        self.assertIn('data-route="/tutor"', html)
        self.assertIn('data-i18n="drawer_tutor"', html)
        self.assertLess(html.index('data-i18n="nav_explore"'), html.index('data-i18n="drawer_tutor"'))
        self.assertLess(html.index('data-i18n="drawer_tutor"'), html.index('data-i18n="menu_account_settings"'))

        for route in ("/login", "/register", "/onboarding", "/account", "/explore", "/tutor"):
            r_status, r_html = self._req(route)
            self.assertEqual(r_status, 200)
            self.assertIn("UNISUP", r_html)

        status, svg = self._req("/assets/hero-grid.svg")
        self.assertEqual(status, 200)
        self.assertIn("<svg", svg)

        status, css = self._req("/css/base.css")
        self.assertEqual(status, 200)
        self.assertIn("--blue-primary", css)

        status, theme_css = self._req("/css/theme.css")
        self.assertEqual(status, 200)
        self.assertIn('[data-theme="dark"]', theme_css)

        status, theme_js = self._req("/js/theme.js")
        self.assertEqual(status, 200)
        self.assertIn("UniSupTheme", theme_js)

        status, _ = self._req("/../../.env.example")
        self.assertEqual(status, 404)

    def test_02_categories_and_criteria_bilingual(self) -> None:
        status, cats_en = self._req("/api/categories?lang=en")
        self.assertEqual(status, 200)
        codes = {c["code"] for c in cats_en["categories"]}
        self.assertIn("public_university", codes)
        self.assertIn("private_university", codes)
        self.assertIn("grande_ecole", codes)
        self.assertIn("applied_sciences", codes)
        self.assertIn("vocational_alternance", codes)
        self.assertGreaterEqual(len(codes), 11)

        status, cats_fr = self._req("/api/categories?lang=fr")
        self.assertEqual(status, 200)
        fr_names = {c["code"]: c["name"] for c in cats_fr["categories"]}
        self.assertEqual(fr_names["public_university"], "Université publique")

        status, cats_de = self._req("/api/categories?lang=de")
        self.assertEqual(status, 200)
        self.assertGreaterEqual(len(cats_de["categories"]), 11)

        status, unis_de = self._req("/api/universities?lang=de&limit=3")
        self.assertEqual(status, 200)
        self.assertIn("universities", unis_de)

        status, crit_de = self._req("/api/criteria?lang=de")
        self.assertEqual(status, 200)
        self.assertEqual(len(crit_de["groups"]), 8)

        status, crit_fr = self._req("/api/criteria?lang=fr")
        self.assertEqual(status, 200)
        groups = crit_fr["groups"]
        self.assertEqual([g["code"] for g in groups], ["A", "B", "C", "D", "E", "F", "G", "H"])
        total_criteria = sum(len(g["criteria"]) for g in groups)
        self.assertGreaterEqual(total_criteria, 68)

    def test_03_auth_lifecycle(self) -> None:
        status, reg = self._req(
            "/api/auth/register",
            method="POST",
            body={
                "email": "alice@example.eu",
                "password": _ALICE_PW,
                "full_name": "Alice Dupont",
                "preferred_lang": "fr",
                "grade_avg": 15.5,
                "budget_max_eur": 3000,
            },
        )
        self.assertEqual(status, 201)
        token = reg["token"]
        self.assertEqual(reg["user"]["email"], "alice@example.eu")

        status, _ = self._req(
            "/api/auth/register",
            method="POST",
            body={"email": "alice@example.eu", "password": _ALICE_PW},
        )
        self.assertEqual(status, 409)

        status, _ = self._req("/api/auth/me")
        self.assertEqual(status, 401)

        status, me = self._req("/api/auth/me", token=token)
        self.assertEqual(status, 200)
        self.assertEqual(me["user"]["full_name"], "Alice Dupont")

        status, _ = self._req("/api/auth/logout", method="POST", body={}, token=token)
        self.assertEqual(status, 200)

        status, _ = self._req("/api/auth/me", token=token)
        self.assertEqual(status, 401)

        status, _ = self._req(
            "/api/auth/login",
            method="POST",
            body={"email": "alice@example.eu", "password": "wrong"},
        )
        self.assertEqual(status, 401)

        status, login = self._req(
            "/api/auth/login",
            method="POST",
            body={"email": "alice@example.eu", "password": _ALICE_PW},
        )
        self.assertEqual(status, 200)
        self.__class__.token = login["token"]

    def test_04_dynamic_criteria_and_c_search(self) -> None:
        from project.server import db as server_db

        with server_db.get_connection(self.__class__.db_path) as conn:
            conn.execute("UPDATE users SET role = 'admin'")
            conn.commit()
        token = self.__class__.token

        # Add a brand new criterion at runtime without touching schema or C code
        status, created_crit = self._req(
            "/api/criteria",
            method="POST",
            token=token,
            body={
                "group_code": "H",
                "code": "esports_arena",
                "name_en": "Campus Esports Arena",
                "name_fr": "Arène Esport sur le campus",
                "value_type": "boolean",
                "default_weight": 2.0,
            },
        )
        self.assertEqual(status, 201)
        self.assertEqual(created_crit["criterion"]["code"], "esports_arena")

        # Create 2 universities using both seeded and brand-new dynamic criteria
        status, u1 = self._req(
            "/api/universities",
            method="POST",
            token=token,
            body={
                "slug": "lille-tech",
                "name_en": "Lille Institute of Technology",
                "name_fr": "Institut de Technologie de Lille",
                "country_code": "FR",
                "city": "Lille",
                "category_code": "engineering_school",
                "is_public": True,
                "acceptance_rate": 30.0,
                "min_grade": 14.0,
                "tuition_annual_eur": 601,
                "criteria_values": {
                    "tuition_annual_eur": 601,
                    "instruction_language": "bilingual",
                    "esports_arena": True,
                },
            },
        )
        self.assertEqual(status, 201)

        status, u2 = self._req(
            "/api/universities",
            method="POST",
            token=token,
            body={
                "slug": "munich-private-biz",
                "name_en": "Munich Private Business Academy",
                "name_fr": "Académie de Commerce de Munich",
                "country_code": "DE",
                "city": "Munich",
                "category_code": "business_school",
                "is_public": False,
                "acceptance_rate": 55.0,
                "min_grade": 12.0,
                "tuition_annual_eur": 12000,
                "criteria_values": {
                    "tuition_annual_eur": 12000,
                    "instruction_language": "english_taught",
                    "esports_arena": False,
                },
            },
        )
        self.assertEqual(status, 201)

        # Save dynamic preferences for authenticated user
        status, saved = self._req(
            "/api/preferences",
            method="PUT",
            token=token,
            body={
                "grade_avg": 15.5,
                "budget_max_eur": 15000,
                "preferences": [
                    {"code": "tuition_annual_eur", "target_num": 1000, "weight": 2.0},
                    {"code": "instruction_language", "target_text": "bilingual", "weight": 1.5},
                    {"code": "esports_arena", "target_bool": True, "weight": 2.0},
                ],
            },
        )
        self.assertEqual(status, 200)
        self.assertEqual(len(saved["data"]["preferences"]), 3)

        # Search using saved preferences via C engine
        status, res = self._req("/api/search", method="POST", token=token, body={})
        self.assertEqual(status, 200)
        self.assertEqual(res["engine"], "c")
        self.assertEqual(res["count"], 2)
        self.assertEqual(res["results"][0]["slug"], "lille-tech")
        self.assertGreater(res["results"][0]["match_score"], res["results"][1]["match_score"])
        self.assertGreater(res["results"][0]["admission_probability"], 30.0)

        # Filter by budget & country
        status, filtered = self._req(
            "/api/search",
            method="POST",
            token=token,
            body={"country_code": "FR", "max_budget_eur": 1000},
        )
        self.assertEqual(status, 200)
        self.assertEqual(filtered["count"], 1)
        self.assertEqual(filtered["results"][0]["slug"], "lille-tech")

        # Multi-select category_ids & country_codes (used by onboarding suggestions)
        status, multi = self._req(
            "/api/search",
            method="POST",
            token=token,
            body={
                "category_ids": [u2["university"]["category_id"]],
                "country_codes": ["DE", "NL"],
            },
        )
        self.assertEqual(status, 200)
        self.assertEqual(multi["count"], 1)
        self.assertEqual(multi["results"][0]["slug"], "munich-private-biz")

        # Save home_city via preferences & filter by distance/target_cities
        status, saved_home = self._req(
            "/api/preferences",
            method="PUT",
            token=token,
            body={"home_city": "Lille"},
        )
        self.assertEqual(status, 200)
        self.assertEqual(saved_home["data"]["home_city"], "Lille")

        status, dist_res = self._req(
            "/api/search",
            method="POST",
            token=token,
            body={"home_city": "Lille", "max_distance_km": 50},
        )
        self.assertEqual(status, 200)
        self.assertEqual(dist_res["count"], 1)
        self.assertEqual(dist_res["results"][0]["slug"], "lille-tech")
        self.assertEqual(dist_res["results"][0]["distance_km"], 0.0)

        status, pref_city_res = self._req(
            "/api/search",
            method="POST",
            token=token,
            body={"home_city": "Lille", "prefer_city": "Lille"},
        )
        self.assertEqual(status, 200)
        self.assertEqual(pref_city_res["results"][0]["slug"], "lille-tech")

        # Detail endpoint
        uni_id = u1["university"]["id"]
        status, detail = self._req(f"/api/universities/{uni_id}?lang=fr")
        self.assertEqual(status, 200)
        self.assertEqual(detail["university"]["name"], "Institut de Technologie de Lille")

        # AI tutor stub endpoint
        status, tutor = self._req(
            "/api/tutor/advice?lang=fr",
            method="POST",
            token=token,
            body={"prompt": "Je veux devenir ingénieur IA", "target_career": "Ingénieur IA"},
        )
        self.assertEqual(status, 200)
        self.assertEqual(tutor["status"], "stub")
        self.assertEqual(tutor["lang"], "fr")


    def test_05_account_management(self) -> None:
        status, reg = self._req(
            "/api/auth/register",
            method="POST",
            body={"email": "bob@example.eu", "password": _BOB_PW, "full_name": "Bob"},
        )
        self.assertEqual(status, 201)
        token = reg["token"]
        self._req(
            "/api/auth/register",
            method="POST",
            body={"email": "taken@example.eu", "password": _OTHER_PW},
        )

        status, _ = self._req("/api/auth/me", method="PUT", body={"full_name": "Nope"})
        self.assertEqual(status, 401)

        status, body = self._req(
            "/api/auth/me",
            method="PUT",
            body={
                "full_name": "  Bob Martin ",
                "email": "Bob.Martin@Example.eu",
                "home_country": "de",
                "home_city": "Köln",
                "preferred_lang": "de",
            },
            token=token,
        )
        self.assertEqual(status, 200)
        user = body["user"]
        self.assertEqual(user["full_name"], "Bob Martin")
        self.assertEqual(user["email"], "bob.martin@example.eu")
        self.assertEqual(user["home_country"], "DE")
        self.assertEqual(user["home_city"], "Köln")
        self.assertEqual(user["preferred_lang"], "de")

        status, _ = self._req("/api/auth/me", method="PUT", body={"email": "taken@example.eu"}, token=token)
        self.assertEqual(status, 409)
        status, _ = self._req("/api/auth/me", method="PUT", body={"email": "not-an-email"}, token=token)
        self.assertEqual(status, 400)
        status, _ = self._req("/api/auth/me", method="PUT", body={"full_name": "x" * 500}, token=token)
        self.assertEqual(status, 400)

        status, other = self._req(
            "/api/auth/login",
            method="POST",
            body={"email": "bob.martin@example.eu", "password": _BOB_PW},
        )
        self.assertEqual(status, 200)
        other_token = other["token"]

        status, _ = self._req(
            "/api/auth/password",
            method="PUT",
            body={"current_password": "wrong-one", "new_password": _BOB_NEW_PW},
            token=token,
        )
        self.assertEqual(status, 403)
        status, _ = self._req(
            "/api/auth/password",
            method="PUT",
            body={"current_password": _BOB_PW, "new_password": "123"},
            token=token,
        )
        self.assertEqual(status, 400)
        status, _ = self._req(
            "/api/auth/password",
            method="PUT",
            body={"current_password": _BOB_PW, "new_password": _BOB_NEW_PW},
            token=token,
        )
        self.assertEqual(status, 200)

        # The session that changed the password survives, the other one is revoked.
        self.assertEqual(self._req("/api/auth/me", token=token)[0], 200)
        self.assertEqual(self._req("/api/auth/me", token=other_token)[0], 401)
        status, _ = self._req(
            "/api/auth/login",
            method="POST",
            body={"email": "bob.martin@example.eu", "password": _BOB_NEW_PW},
        )
        self.assertEqual(status, 200)

        status, _ = self._req("/api/auth/me", method="DELETE", body={"password": _BOB_PW}, token=token)
        self.assertEqual(status, 403)
        status, _ = self._req("/api/auth/me", method="DELETE", body={"password": _BOB_NEW_PW}, token=token)
        self.assertEqual(status, 200)
        self.assertEqual(self._req("/api/auth/me", token=token)[0], 401)
        status, _ = self._req(
            "/api/auth/login",
            method="POST",
            body={"email": "bob.martin@example.eu", "password": _BOB_NEW_PW},
        )
        self.assertEqual(status, 401)

    def test_save_preferences_deduplicates_duplicate_criterion_ids(self) -> None:
        status, reg = self._req(
            "/api/auth/register",
            method="POST",
            body={"email": "dup-prefs@example.eu", "password": _ALICE_PW, "full_name": "Dup Test"},
        )
        self.assertEqual(status, 201)
        token = reg["token"]

        _, crit_body = self._req("/api/criteria")
        crit_id = crit_body["groups"][0]["criteria"][0]["id"]
        status, saved = self._req(
            "/api/preferences",
            method="PUT",
            body={
                "preferences": [
                    {"criterion_id": crit_id, "weight": 1.6},
                    {"criterion_id": crit_id, "weight": 2.1},
                ],
            },
            token=token,
        )
        self.assertEqual(status, 200)
        self.assertEqual(len(saved["data"]["preferences"]), 1)
        self.assertEqual(saved["data"]["preferences"][0]["weight"], 2.1)

if __name__ == "__main__":
    unittest.main()
