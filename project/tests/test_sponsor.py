"""Paid placement: simulated checkout, sponsored slots that respect the student's search, stats."""

from pathlib import Path
import sys
import unittest

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from project.server import db
from project.tests.test_school import SchoolTestCase


class SponsorTest(SchoolTestCase):
    def test_only_schools_can_buy(self) -> None:
        token, _ = self.student()
        status, _ = self.req("/api/school/sponsorship", "POST", {"plan": "month"}, token)
        self.assertEqual(status, 403)
        status, _ = self.req("/api/school/sponsorship", "POST", {"plan": "month"})
        self.assertEqual(status, 401)

    def test_unknown_plan_is_rejected(self) -> None:
        token, _ = self.school(self.leuven)
        status, _ = self.req("/api/school/sponsorship", "POST", {"plan": "forever"}, token)
        self.assertEqual(status, 400)

    def test_checkout_is_simulated_and_extends(self) -> None:
        token, _ = self.school(self.delft)
        status, res = self.req("/api/school/sponsorship", "GET", None, token)
        self.assertEqual(status, 200, res)
        self.assertIsNone(res["active"])
        self.assertTrue(res["payment_simulated"])
        status, res = self.req("/api/school/sponsorship", "POST", {"plan": "month"}, token)
        self.assertEqual(status, 200, res)
        self.assertIsNotNone(res["active"])
        self.assertTrue(res["history"][0]["payment_ref"].startswith("SIMULATED-"))
        first_until = res["active"]["until"]
        status, res = self.req("/api/school/sponsorship", "POST", {"plan": "month"}, token)
        self.assertGreater(res["active"]["until"], first_until)  # stacked, not overlapping
        status, res = self.req("/api/school/sponsorship/cancel", "POST", {}, token)
        self.assertEqual(status, 200, res)
        self.assertIsNone(res["active"])

    def test_slots_follow_the_search_and_count_displays(self) -> None:
        token, _ = self.school(self.munich)
        self.req("/api/school/sponsorship", "POST", {"plan": "month"}, token)
        try:
            status, res = self.req("/api/sponsored", "POST", {"context": "explore", "search": {"country_codes": ["DE"]}})
            self.assertEqual(status, 200, res)
            ids = [r["id"] for r in res["results"]]
            self.assertIn(self.munich, ids)
            self.assertTrue(all(r["sponsored"] for r in res["results"]))
            self.assertLessEqual(len(ids), 2)

            # a search the school does not fit never shows it
            status, res = self.req("/api/sponsored", "POST", {"context": "explore", "search": {"country_codes": ["NL"]}})
            self.assertEqual(status, 200, res)
            self.assertNotIn(self.munich, [r["id"] for r in res["results"]])

            self.req("/api/sponsored/click", "POST", {"university_id": self.munich, "context": "explore"})
            status, res = self.req("/api/school/sponsorship", "GET", None, token)
            self.assertEqual(res["stats"]["impressions"], 1)
            self.assertEqual(res["stats"]["clicks"], 1)
        finally:
            self.req("/api/school/sponsorship/cancel", "POST", {}, token)

    def test_bad_context_and_clicks_on_unsponsored(self) -> None:
        status, _ = self.req("/api/sponsored", "POST", {"context": "ads", "search": {}})
        self.assertEqual(status, 400)
        status, _ = self.req("/api/sponsored/click", "POST", {"university_id": self.leuven, "context": "explore"})
        self.assertEqual(status, 200)
        with db.get_connection(self.db_path) as conn:
            n = conn.execute("SELECT COUNT(*) FROM sponsor_events WHERE university_id = ?", (self.leuven,)).fetchone()[0]
        self.assertEqual(n, 0)

    def test_demo_preview_is_flagged_and_not_logged(self) -> None:
        status, res = self.req("/api/sponsored", "POST", {"context": "matches", "search": {"country_codes": ["DE", "NL", "BE"]}, "preview": True})
        self.assertEqual(status, 200, res)
        self.assertEqual(len(res["results"]), 1)
        self.assertTrue(res["results"][0]["preview"])
        status, res = self.req("/api/sponsored", "POST", {"context": "matches", "search": {"country_codes": ["DE"]}})
        self.assertEqual(res["results"], [])  # without the demo flag, no paying school means no slot
        with db.get_connection(self.db_path) as conn:
            self.assertEqual(conn.execute("SELECT COUNT(*) FROM sponsor_events WHERE context = 'matches'").fetchone()[0], 0)

    def test_organic_search_is_unchanged(self) -> None:
        body = {"country_codes": ["DE", "NL", "BE"], "limit": 10}
        _, before = self.req("/api/search", "POST", body)
        token, _ = self.school(self.leuven)
        self.req("/api/school/sponsorship", "POST", {"plan": "quarter"}, token)
        try:
            _, after = self.req("/api/search", "POST", body)
            self.assertEqual([r["id"] for r in before["results"]], [r["id"] for r in after["results"]])
        finally:
            self.req("/api/school/sponsorship/cancel", "POST", {}, token)


if __name__ == "__main__":
    unittest.main()
