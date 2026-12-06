"""Security proof tests for UniSup (CybeDefend / Deep Security Auditor).

Marked run (suite stays green until fixes are applied):
    python3 -m unittest discover -s project/tests -p "test_*.py"

Raw run (each proof fails on its own assertion):
    CYBEDEFEND_RAW=1 python3 -m unittest project/tests/security/test_security_audit.py
"""

import ctypes
import http.client
import json
import os
from pathlib import Path
import secrets
import subprocess
import sys
import tempfile
import threading
import unittest
from unittest.mock import patch
from urllib.error import HTTPError
from urllib.request import Request, urlopen

REPO_ROOT = Path(__file__).resolve().parents[3]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from project.server import config
from project.server.main import create_server

_TEST_PW = secrets.token_urlsafe(12)
_WRONG_PW = secrets.token_urlsafe(12)

# All security proofs are now active regression tests (expected to pass).
def proof(test):
    return test


class SecurityProofTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls._tmpdir = tempfile.TemporaryDirectory()
        cls.db_path = os.path.join(cls._tmpdir.name, "test_security_unisup.db")
        cls.server = create_server(host="127.0.0.1", port=0, db_path=cls.db_path)
        host, port = cls.server.server_address
        cls.base_url = f"http://{host}:{port}"
        cls.host = host
        cls.port = port
        cls.thread = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()

        # Register a standard student account (open self-registration)
        status, body = cls._json_req(
            "POST",
            "/api/auth/register",
            {
                "email": "student_attacker@example.com",
                "password": _TEST_PW,
                "full_name": "Student Attacker",
            },
        )
        assert status == 201, f"Setup register failed: {status} {body}"
        cls.student_token = body["token"]

    @classmethod
    def tearDownClass(cls) -> None:
        cls.server.shutdown()
        cls.server.server_close()
        cls._tmpdir.cleanup()

    @classmethod
    def _json_req(cls, method: str, path: str, data=None, token: str = None):
        headers = {"Content-Type": "application/json"}
        if token:
            headers["Authorization"] = f"Bearer {token}"
        raw = json.dumps(data).encode("utf-8") if data is not None else None
        req = Request(f"{cls.base_url}{path}", data=raw, headers=headers, method=method)
        try:
            with urlopen(req, timeout=10) as resp:
                return resp.status, json.loads(resp.read().decode("utf-8"))
        except HTTPError as err:
            try:
                return err.code, json.loads(err.read().decode("utf-8"))
            finally:
                err.close()

    @proof
    def test_security_unauthenticated_cannot_trigger_parcoursup_sync(self) -> None:
        """POST /api/gov/parcoursup/sync must require authentication and admin role."""
        with patch("project.server.gov_api_service.sync_all_parcoursup_datasets", return_value={"total": 0}):
            status, _ = self._json_req("POST", "/api/gov/parcoursup/sync", {})
        self.assertIn(
            status,
            (401, 403),
            f"Unauthenticated caller triggered Parcoursup sync (got HTTP {status})",
        )

    @proof
    def test_security_student_cannot_create_global_criteria(self) -> None:
        """POST /api/criteria must reject standard 'student' accounts."""
        status, _ = self._json_req(
            "POST",
            "/api/criteria",
            {
                "group_code": "A",
                "code": "evil_criterion",
                "name_en": "Evil Criterion",
                "name_fr": "Critere Malveillant",
                "data_type": "numeric",
            },
            token=self.student_token,
        )
        self.assertEqual(
            status,
            403,
            f"Standard student account created global criterion (got HTTP {status})",
        )

    @proof
    def test_security_student_cannot_create_global_university(self) -> None:
        """POST /api/universities must reject standard 'student' accounts."""
        status, _ = self._json_req(
            "POST",
            "/api/universities",
            {
                "name_en": "Evil University",
                "name_fr": "Université Malveillante",
                "slug": "evil-university-sec-test",
                "country_code": "FRA",
                "city": "Paris",
                "category_id": 1,
            },
            token=self.student_token,
        )
        self.assertEqual(
            status,
            403,
            f"Standard student account created global university (got HTTP {status})",
        )

    @proof
    def test_security_static_server_blocks_sibling_prefix_traversal(self) -> None:
        """GET /* must not serve files from a sibling directory sharing the 'client' prefix."""
        sibling_dir = config.CLIENT_DIR.parent / "client_security_probe"
        sibling_dir.mkdir(exist_ok=True)
        probe_file = sibling_dir / "secret.txt"
        probe_file.write_text("TOP_SECRET_PROBE", encoding="utf-8")
        try:
            conn = http.client.HTTPConnection(self.host, self.port, timeout=5)
            conn.request("GET", "/../client_security_probe/secret.txt")
            resp = conn.getresponse()
            body = resp.read().decode("utf-8", errors="replace")
            conn.close()
            self.assertNotEqual(
                resp.status,
                200,
                f"Static server served sibling-directory file outside CLIENT_DIR (body={body!r})",
            )
        finally:
            if probe_file.exists():
                probe_file.unlink()
            if sibling_dir.exists():
                sibling_dir.rmdir()

    @proof
    def test_security_search_limit_zero_or_overflow_does_not_bypass_pagination(self) -> None:
        """POST /api/search must reject limit=0 / 2**32 instead of returning unbounded results."""
        status, body = self._json_req("POST", "/api/search", {"limit": 4294967296})
        self.assertEqual(
            status,
            400,
            f"limit=2**32 was accepted (status={status}, count={body.get('count')}) and wrapped to 0 in ctypes.c_int",
        )

    @proof
    def test_security_search_category_id_overflow_does_not_bypass_filter(self) -> None:
        """POST /api/search must reject category_id >= 2**31 instead of wrapping negative in C."""
        status, body = self._json_req("POST", "/api/search", {"category_id": 2147483648, "limit": 5})
        self.assertEqual(
            status,
            400,
            f"category_id=2**31 wrapped negative in ctypes.c_int and bypassed filter (got HTTP {status})",
        )

    @proof
    def test_security_universities_invalid_category_id_returns_400(self) -> None:
        """GET /api/universities?category_id=abc must return 400, not crash the handler."""
        conn = http.client.HTTPConnection(self.host, self.port, timeout=5)
        conn.request("GET", "/api/universities?category_id=abc")
        try:
            resp = conn.getresponse()
            status = resp.status
        except http.client.HTTPException as exc:
            self.fail(f"Handler crashed and dropped connection on invalid category_id: {exc}")
        finally:
            conn.close()
        self.assertEqual(status, 400, f"Expected 400 on invalid category_id, got {status}")

    @proof
    def test_security_register_invalid_numeric_fields_return_400(self) -> None:
        """POST /api/auth/register must return 400 on non-numeric grade_avg, not crash."""
        conn = http.client.HTTPConnection(self.host, self.port, timeout=5)
        payload = json.dumps(
            {
                "email": "badnum@example.com",
                "password": _TEST_PW,
                "grade_avg": "not_a_number",
            }
        )
        conn.request("POST", "/api/auth/register", body=payload, headers={"Content-Type": "application/json"})
        try:
            resp = conn.getresponse()
            status = resp.status
        except http.client.HTTPException as exc:
            self.fail(f"Handler crashed on non-numeric grade_avg: {exc}")
        finally:
            conn.close()
        self.assertEqual(status, 400, f"Expected 400 on invalid grade_avg, got {status}")

    @proof
    def test_security_preferences_malformed_item_returns_400(self) -> None:
        """PUT /api/preferences must return 400 on non-dict preference items, not crash."""
        conn = http.client.HTTPConnection(self.host, self.port, timeout=5)
        payload = json.dumps({"preferences": ["not_a_dict"]})
        conn.request(
            "PUT",
            "/api/preferences",
            body=payload,
            headers={"Content-Type": "application/json", "Authorization": f"Bearer {self.student_token}"},
        )
        try:
            resp = conn.getresponse()
            status = resp.status
        except http.client.HTTPException as exc:
            self.fail(f"Handler crashed on malformed preferences item: {exc}")
        finally:
            conn.close()
        self.assertEqual(status, 400, f"Expected 400 on malformed preferences item, got {status}")

    @proof
    def test_security_university_rejects_javascript_website_uri(self) -> None:
        """POST /api/universities (or university creation) must reject javascript: URIs in website."""
        from project.server import db, university_service

        with db.get_connection(self.db_path) as conn:
            status, body = university_service.create_university(
                conn,
                {
                    "name_en": "XSS Uni",
                    "name_fr": "XSS Uni",
                    "slug": "xss-uni-sec-test",
                    "country_code": "FRA",
                    "city": "Lyon",
                    "category_id": 1,
                    "website": "javascript:alert(1)",
                },
                "en",
            )
        self.assertEqual(
            status,
            400,
            f"university_service.create_university accepted javascript: URI (status={status}, body={body})",
        )

    @proof
    def test_security_c_engine_handles_null_criteria_pointer(self) -> None:
        """C search_universities must not segfault when num_criteria > 0 and criteria is NULL."""
        code = """
import ctypes
from project.server import search_bridge
lib = search_bridge.load_c_engine()
assert lib is not None
u = (search_bridge.CUniversityItem * 1)()
u[0].university_id = 1
u[0].category_id = 1
u[0].country_code = b"FRA"
u[0].is_public = 1
u[0].acceptance_rate = 50.0
u[0].min_grade = 10.0
u[0].tuition_annual_eur = 0.0
u[0].latitude = 48.85
u[0].longitude = 2.35
u[0].num_criteria = 1
u[0].criteria = None

p = (search_bridge.CQueryPref * 1)()
p[0].criterion_id = 1
p[0].data_type = 0
p[0].weight = 1.0
p[0].target_num = 5.0

q = search_bridge.CSearchQuery()
q.category_id = -1
q.public_filter = -1
q.country_code = b""
q.student_grade = -1.0
q.max_budget = -1.0
q.max_results = 10
q.num_prefs = 1
q.prefs = p

res = (search_bridge.CSearchResult * 1)()
lib.search_universities(u, 1, ctypes.byref(q), res)
"""
        proc = subprocess.run(
            [sys.executable, "-c", code],
            cwd=str(REPO_ROOT),
            capture_output=True,
            text=True,
            timeout=5,
        )
        self.assertEqual(
            proc.returncode,
            0,
            f"C engine crashed (exit {proc.returncode}) on NULL criteria pointer",
        )

    @proof
    def test_security_get_wishlist_item_does_not_crash_or_delete(self) -> None:
        """GET /api/wishlist/<id> must not crash unauthenticated or delete state."""
        conn = http.client.HTTPConnection(self.host, self.port, timeout=5)
        conn.request("GET", "/api/wishlist/1")
        resp = conn.getresponse()
        resp.read()
        conn.close()
        self.assertEqual(resp.status, 404)

    @proof
    def test_security_eu_institutions_error_is_sanitized(self) -> None:
        """502 from /api/eu/institutions must not leak internal upstream URLs or exceptions."""
        import requests as req_lib

        with patch(
            "project.server.gov_api_service.fetch_european_institutions",
            side_effect=req_lib.ConnectionError("secret internal upstream http://10.0.0.5/private"),
        ):
            status, body = self._json_req("GET", "/api/eu/institutions")
        self.assertEqual(status, 502)
        self.assertNotIn("10.0.0.5", body.get("error", ""))
        self.assertNotIn("private", body.get("error", ""))

    @proof
    def test_security_headers_and_cors_hardening(self) -> None:
        """HTML and API responses must include security headers and avoid wildcard CORS."""
        conn = http.client.HTTPConnection(self.host, self.port, timeout=5)
        conn.request("GET", "/")
        html_resp = conn.getresponse()
        html_resp.read()
        self.assertIn("default-src 'self'", html_resp.getheader("Content-Security-Policy", ""))
        self.assertEqual(html_resp.getheader("X-Frame-Options"), "DENY")
        self.assertEqual(html_resp.getheader("X-Content-Type-Options"), "nosniff")
        self.assertEqual(html_resp.getheader("Referrer-Policy"), "strict-origin-when-cross-origin")

        conn.request("GET", "/api/health", headers={"Origin": "https://evil.example"})
        api_resp = conn.getresponse()
        api_resp.read()
        conn.close()
        self.assertIsNone(api_resp.getheader("Access-Control-Allow-Origin"))
        self.assertEqual(api_resp.getheader("Cache-Control"), "no-store")

    @proof
    def test_security_negative_content_length_rejected(self) -> None:
        """Negative Content-Length must return 400 instead of being treated as empty JSON."""
        conn = http.client.HTTPConnection(self.host, self.port, timeout=5)
        conn.request("POST", "/api/search", body=b"", headers={"Content-Length": "-1"})
        resp = conn.getresponse()
        resp.read()
        conn.close()
        self.assertEqual(resp.status, 400)

    @proof
    def test_security_criteria_and_preferences_reject_invalid_types(self) -> None:
        """Malformed numeric/string payloads in criteria_service must return 400, not crash."""
        from project.server import criteria_service, db

        with db.get_connection(self.db_path) as conn:
            status, _ = criteria_service.create_criterion(
                conn,
                {
                    "group_code": "A",
                    "code": "bad weight!",
                    "name_en": "Bad",
                    "default_weight": "not_a_float",
                },
                "en",
            )
            self.assertEqual(status, 400)
            status, _ = criteria_service.create_criterion(
                conn,
                {
                    "group_code": "A",
                    "code": "valid_code",
                    "name_en": "Valid",
                    "default_weight": "NaN",
                },
                "en",
            )
            self.assertEqual(status, 400)

        status, _ = self._json_req(
            "PUT",
            "/api/preferences",
            {"grade_avg": 99.0},
            token=self.student_token,
        )
        self.assertEqual(status, 400)

        status, _ = self._json_req(
            "PUT",
            "/api/preferences",
            {"preferences": [{"code": "instruction_language", "target_text": {"nested": "bad"}}]},
            token=self.student_token,
        )
        self.assertEqual(status, 400)

    @proof
    def test_security_login_rate_limiting_throttles_bruteforce(self) -> None:
        """Repeated failed logins for one email must trigger HTTP 429."""
        email = "bruteforce_target@example.com"
        self._json_req("POST", "/api/auth/register", {"email": email, "password": _TEST_PW})
        statuses = []
        for _ in range(11):
            status, _ = self._json_req("POST", "/api/auth/login", {"email": email, "password": _WRONG_PW})
            statuses.append(status)
        self.assertEqual(statuses[-1], 429)

    @proof
    def test_security_external_cdn_assets_have_sri(self) -> None:
        """External CDN assets in index.html must declare Subresource Integrity hashes."""
        html = (config.CLIENT_DIR / "index.html").read_text(encoding="utf-8")
        self.assertIn("https://unpkg.com/leaflet@1.9.4/dist/leaflet.css", html)
        self.assertIn('integrity="sha256-p4NxAoJBhIIN+hmNHrzRCf9tD/miZyoHS5obTRR9BMY="', html)
        self.assertIn('integrity="sha256-20nQCchB9co0qIjJZRGuk2/Z9VM+kNiyxNV1lvTlZBo="', html)

    @proof
    def test_security_c_engine_handles_nan_weights_and_values(self) -> None:
        """C search_universities must ignore NaN weights and not propagate NaN scores."""
        code = """
import ctypes, math
from project.server import search_bridge
lib = search_bridge.load_c_engine()
c_val = (search_bridge.CCriterionVal * 1)()
c_val[0] = search_bridge.CCriterionVal(criterion_id=1, value_type=0, num_val=float('nan'), bool_val=0)
u = (search_bridge.CUniversityItem * 1)()
u[0].id = 1
u[0].category_id = 1
u[0].country_code = b"FR"
u[0].is_public = 1
u[0].acceptance_rate = 50.0
u[0].min_grade = 10.0
u[0].tuition_eur = 0.0
u[0].num_criteria = 1
u[0].criteria = c_val

p = (search_bridge.CQueryPref * 2)()
p[0] = search_bridge.CQueryPref(1, 0, 5.0, 0, float('nan'), 1, 0, -1e12, 1e12, 10.0)
p[1] = search_bridge.CQueryPref(1, 0, 5.0, 0, 1.0, 1, 0, -1e12, 1e12, 10.0)

q = search_bridge.CSearchQuery(-1, -1, b"", 12.0, -1.0, 10, 2, p, 4.0, 0.35)
res = (search_bridge.CSearchResult * 1)()
n = lib.search_universities(u, 1, ctypes.byref(q), res)
assert n == 1
assert math.isfinite(res[0].match_score), res[0].match_score
assert math.isfinite(res[0].rank_score), res[0].rank_score
"""
        proc = subprocess.run(
            [sys.executable, "-c", code],
            cwd=str(REPO_ROOT),
            capture_output=True,
            text=True,
            timeout=5,
        )
        self.assertEqual(proc.returncode, 0, proc.stderr)
