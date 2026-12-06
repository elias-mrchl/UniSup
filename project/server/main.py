"""UniSup HTTP server built on Python's standard http.server module."""

from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import mimetypes
import os
from pathlib import Path
from typing import Any, Optional
from urllib.parse import parse_qs, urlparse

import requests

from . import (
    admin_service,
    ai_tutor,
    auth,
    config,
    countries,
    criteria_service,
    db,
    gov_api_service,
    places,
    school_api,
    search_bridge,
    sponsor_service,
    university_service,
    wishlist_service,
)
from .i18n import msg, resolve_lang
from .textnorm import fold


MAX_JSON_BODY_BYTES = 1_048_576
_HTML_CSP = (
    "default-src 'self'; "
    "script-src 'self' 'sha256-TTVT59N0A1LP/lxV1rxh8dJjcvcergyr/Z3rgjzfR/M=' https://unpkg.com; "
    "style-src 'self' 'unsafe-inline' https://fonts.googleapis.com https://unpkg.com; "
    "font-src 'self' https://fonts.gstatic.com; "
    "img-src 'self' data: https://tile.openstreetmap.org https://*.tile.openstreetmap.org https://unpkg.com; "
    "frame-src https://www.youtube-nocookie.com; "
    "connect-src 'self'; "
    "object-src 'none'; "
    "base-uri 'self'; "
    "frame-ancestors 'none'; "
    "form-action 'self'"
)


class _UniSupHTTPServer(ThreadingHTTPServer):
    daemon_threads = True


class UniSupRequestHandler(BaseHTTPRequestHandler):
    """HTTP request router for UniSup REST API and static frontend."""

    db_path: Optional[str] = None
    protocol_version = "HTTP/1.1"

    def log_message(self, format: str, *args: Any) -> None:
        return

    def _send_security_headers(self, *, is_html: bool = False, is_api: bool = False) -> None:
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("X-Frame-Options", "DENY")
        self.send_header("Referrer-Policy", "strict-origin-when-cross-origin")
        self.send_header("Permissions-Policy", "camera=(), geolocation=(), microphone=()")
        self.send_header("Cross-Origin-Resource-Policy", "same-origin")
        if is_html:
            self.send_header("Content-Security-Policy", _HTML_CSP)
            self.send_header("Cross-Origin-Opener-Policy", "same-origin-allow-popups")
        if is_api:
            self.send_header("Cache-Control", "no-store")

    def _allowed_cors_origin(self) -> Optional[str]:
        origin = (self.headers.get("Origin") or "").strip()
        if not origin:
            return None
        if config.CORS_ORIGIN:
            allowed = {o.strip() for o in config.CORS_ORIGIN.split(",") if o.strip()}
            if "*" in allowed or origin in allowed:
                return origin
            return None
        host = (self.headers.get("Host") or "").strip()
        if host and origin in (f"http://{host}", f"https://{host}"):
            return origin
        return None

    def _send_cors_headers(self) -> None:
        allowed_origin = self._allowed_cors_origin()
        if allowed_origin:
            self.send_header("Access-Control-Allow-Origin", allowed_origin)
            self.send_header("Vary", "Origin")
        self.send_header("Access-Control-Allow-Headers", "Content-Type, Authorization, Accept-Language")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, PUT, PATCH, DELETE, OPTIONS")

    def _send_json(self, status: int, payload: Any) -> None:
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self._send_cors_headers()
        self._send_security_headers(is_api=True)
        self.end_headers()
        self.wfile.write(body)

    def _read_json(self) -> Optional[dict[str, Any]]:
        raw_len = self.headers.get("Content-Length", "0") or "0"
        try:
            length = int(raw_len)
        except ValueError:
            return None
        if length < 0 or length > MAX_JSON_BODY_BYTES:
            return None
        if length == 0:
            return {}
        raw = self.rfile.read(length)
        try:
            data = json.loads(raw.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError):
            return None
        return data if isinstance(data, dict) else None

    def _serve_static(self, req_path: str) -> None:
        spa_routes = {"", "/", "/login", "/register", "/onboarding", "/account", "/admin", "/explore", "/lookup", "/wishlist", "/tutor", "/school", "/messages",
                      "/legal", "/privacy", "/terms", "/cookies", "/accessibility", "/dev/demo"}
        rel = "index.html" if req_path in spa_routes else req_path.lstrip("/")
        client_root = config.CLIENT_DIR.resolve()
        target = (client_root / rel).resolve()
        if not target.is_relative_to(client_root) or not target.is_file():
            self._send_json(404, {"error": msg("not_found", "en")})
            return
        mime, _ = mimetypes.guess_type(str(target))
        mime = mime or "application/octet-stream"
        content_type = f"{mime}; charset=utf-8" if (mime.startswith("text/") or mime == "application/javascript") else mime
        data = target.read_bytes()
        self.send_response(200)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(data)))
        self._send_security_headers(is_html=(mime == "text/html"))
        self.end_headers()
        self.wfile.write(data)

    @staticmethod
    def _search_places(conn: Any, query: dict[str, list[str]], lang: str) -> list[dict[str, Any]]:
        """Town autocomplete for the onboarding "where do you live" question."""
        text = query.get("q", [""])[0][:80]
        country = countries.normalize_country(query.get("country", [""])[0]) or None
        try:
            limit = max(1, min(int(query.get("limit", ["8"])[0]), 25))
        except ValueError:
            limit = 8
        if len(fold(text)) < 1:
            return []
        uni_cities = places.university_city_index(conn)
        found = places.get_gazetteer().search(
            text, country, limit=limit, boost=lambda p: places.hosts_university(p, uni_cities)
        )
        names = [fold(p.name) for p in found]
        out: list[dict[str, Any]] = []
        for p, key in zip(found, names):
            hosts = places.hosts_university(p, uni_cities)
            hint = None
            if names.count(key) > 1 and not hosts:
                near = places.nearest_university_city(conn, p.lat, p.lon, p.country)
                hint = near[0] if near else None
            out.append(
                {
                    "name": p.name,
                    "country_code": p.country,
                    "country": countries.country_name(p.country, lang),
                    "lat": p.lat,
                    "lon": p.lon,
                    "near": hint,
                    "has_university": hosts,
                }
            )
        return out

    def do_OPTIONS(self) -> None:
        # CORS pre-flight: a 204 must not carry a body (it corrupts HTTP/1.1 keep-alive).
        self.send_response(204)
        self.send_header("Content-Length", "0")
        self._send_cors_headers()
        self.send_header("Access-Control-Max-Age", "600")
        self._send_security_headers()
        self.end_headers()

    def do_GET(self) -> None:
        parsed = urlparse(self.path)
        path = parsed.path
        if not path.startswith("/api/"):
            self._serve_static(path)
            return

        query = parse_qs(parsed.query)
        token = auth.extract_bearer_token(self.headers)
        with db.get_connection(self.db_path) as conn:
            user = auth.get_user_by_token(conn, token)
            lang = resolve_lang(query, self.headers, user)

            if path == "/api/health":
                lib = search_bridge.load_c_engine()
                self._send_json(200, {"status": "ok", "c_engine_loaded": lib is not None, "lang": lang})
                return

            if path == "/api/auth/me":
                if not user:
                    self._send_json(401, {"error": msg("unauthorized", lang)})
                    return
                self._send_json(200, {"user": user})
                return

            if path == "/api/categories":
                self._send_json(200, {"categories": university_service.list_categories(conn, lang)})
                return

            if path == "/api/criteria":
                self._send_json(200, {"groups": criteria_service.list_criteria_grouped(conn, lang)})
                return

            if path == "/api/preferences":
                if not user:
                    self._send_json(401, {"error": msg("unauthorized", lang)})
                    return
                self._send_json(200, criteria_service.get_user_preferences(conn, int(user["id"])))
                return

            if path == "/api/wishlist":
                if not user:
                    self._send_json(401, {"error": msg("unauthorized", lang)})
                    return
                uid = int(user["id"])
                self._send_json(
                    200,
                    {
                        "wishlist": wishlist_service.list_wishlist(conn, uid, lang),
                        "ids": wishlist_service.list_wishlist_ids(conn, uid),
                    },
                )
                return

            if path == "/api/countries":
                counts = {
                    r["country_code"]: int(r["n"])
                    for r in conn.execute(
                        "SELECT UPPER(country_code) AS country_code, COUNT(*) AS n FROM universities GROUP BY 1"
                    ).fetchall()
                }
                self._send_json(200, {"countries": countries.list_countries(lang, counts)})
                return

            if path == "/api/places":
                self._send_json(200, {"places": self._search_places(conn, query, lang)})
                return

            if path == "/api/universities":
                cat_raw = query.get("category_id", [None])[0]
                pub_raw = query.get("is_public", [None])[0]
                try:
                    cat_id = int(cat_raw) if cat_raw else None
                    limit = int(query.get("limit", [str(university_service.DEFAULT_PAGE_SIZE)])[0])
                    offset = int(query.get("offset", ["0"])[0])
                except ValueError:
                    self._send_json(400, {"error": msg("bad_request", lang)})
                    return
                limit = max(1, min(limit, university_service.MAX_PAGE_SIZE))
                offset = max(0, offset)
                unis, total = university_service.list_universities(
                    conn,
                    lang,
                    category_id=cat_id,
                    country_code=query.get("country_code", [None])[0],
                    is_public=None if pub_raw is None else (1 if pub_raw.lower() in ("1", "true") else 0),
                    query_text=query.get("q", [None])[0],
                    limit=limit,
                    offset=offset,
                )
                self._send_json(
                    200,
                    {"universities": unis, "total_count": total, "limit": limit, "offset": offset},
                )
                return

            if path.startswith("/api/universities/"):
                raw_id = path.removeprefix("/api/universities/").strip("/")
                if not raw_id.isdigit():
                    self._send_json(404, {"error": msg("not_found", lang)})
                    return
                detail = university_service.get_university_detail(conn, int(raw_id), lang)
                if not detail:
                    self._send_json(404, {"error": msg("not_found", lang)})
                    return
                self._send_json(200, {"university": detail})
                return

            if path.startswith("/api/gov/parcoursup"):
                if path == "/api/gov/parcoursup/status":
                    self._send_json(200, gov_api_service.get_parcoursup_sync_status(conn))
                    return
                try:
                    limit = int(query.get("limit", ["20" if path != "/api/gov/parcoursup" else "10"])[0])
                    offset = int(query.get("offset", ["0"])[0])
                except ValueError:
                    self._send_json(400, {"error": msg("bad_request", lang)})
                    return
                limit = max(1, min(limit, 100))
                offset = max(0, offset)
                q_text = query.get("q", [None])[0]
                if path == "/api/gov/parcoursup/cartography":
                    self._send_json(
                        200,
                        gov_api_service.query_local_cartography(
                            conn, limit=limit, offset=offset, q=q_text, etab_uai=query.get("etab_uai", [None])[0]
                        ),
                    )
                    return
                if path == "/api/gov/parcoursup/apprenticeships":
                    self._send_json(
                        200,
                        gov_api_service.query_local_apprenticeships(
                            conn, limit=limit, offset=offset, q=q_text, cod_uai=query.get("cod_uai", [None])[0]
                        ),
                    )
                    return
                if path == "/api/gov/parcoursup/specialties":
                    self._send_json(
                        200,
                        gov_api_service.query_local_specialties(conn, limit=limit, offset=offset, q=q_text),
                    )
                    return
                if path == "/api/gov/parcoursup":
                    pub_raw = query.get("is_public", [None])[0]
                    fallback_raw = query.get("remote_fallback", ["1"])[0]
                    self._send_json(
                        200,
                        gov_api_service.query_parcoursup_with_fallback(
                            conn,
                            limit=limit,
                            offset=offset,
                            q=q_text,
                            city=query.get("city", [None])[0],
                            fili=query.get("fili", [None])[0],
                            is_public=None if pub_raw is None else (1 if pub_raw.lower() in ("1", "true") else 0),
                            cod_uai=query.get("cod_uai", [None])[0],
                            session=query.get("session", [None])[0],
                            allow_remote_fallback=fallback_raw != "0",
                        ),
                    )
                    return

            if path == "/api/admin/stats":
                if not user:
                    self._send_json(401, {"error": msg("unauthorized", lang)})
                    return
                if user.get("role") != "admin":
                    self._send_json(403, {"error": "Admin role required"})
                    return
                self._send_json(200, admin_service.get_admin_stats(conn))
                return

            if path == "/api/admin/users":
                if not user:
                    self._send_json(401, {"error": msg("unauthorized", lang)})
                    return
                if user.get("role") != "admin":
                    self._send_json(403, {"error": "Admin role required"})
                    return
                try:
                    limit = int(query.get("limit", ["25"])[0])
                    offset = int(query.get("offset", ["0"])[0])
                except ValueError:
                    self._send_json(400, {"error": msg("bad_request", lang)})
                    return
                self._send_json(
                    200,
                    admin_service.list_users(conn, q=query.get("q", [None])[0], limit=limit, offset=offset),
                )
                return

            if path == "/api/eu/institutions":
                try:
                    limit = int(query.get("limit", ["25"])[0])
                    page = int(query.get("page", ["1"])[0])
                except ValueError:
                    self._send_json(400, {"error": msg("bad_request", lang)})
                    return
                try:
                    data = gov_api_service.fetch_european_institutions(
                        limit=limit,
                        page=page,
                        q=query.get("q", [None])[0],
                        country_code=query.get("country_code", [None])[0],
                    )
                except requests.RequestException:
                    self._send_json(502, {"error": "Upstream request failed"})
                    return
                self._send_json(200, data)
                return

            result = school_api.handle(conn, "GET", path, query, None, user, lang)
            if result:
                self._send_json(*result)
                return

            self._send_json(404, {"error": msg("not_found", lang)})

    def do_POST(self) -> None:
        parsed = urlparse(self.path)
        path = parsed.path
        query = parse_qs(parsed.query)
        token = auth.extract_bearer_token(self.headers)

        with db.get_connection(self.db_path) as conn:
            user = auth.get_user_by_token(conn, token)
            lang = resolve_lang(query, self.headers, user)
            payload = self._read_json()
            if payload is None:
                self._send_json(400, {"error": msg("invalid_json", lang)})
                return

            if path == "/api/auth/register":
                status, body = auth.register_user(conn, payload, lang)
                self._send_json(status, body)
                return

            if path == "/api/auth/login":
                status, body = auth.login_user(conn, payload, lang)
                self._send_json(status, body)
                return

            if path == "/api/auth/logout":
                if not user or not token:
                    self._send_json(401, {"error": msg("unauthorized", lang)})
                    return
                status, body = auth.logout_user(conn, token, lang)
                self._send_json(status, body)
                return

            if path == "/api/criteria":
                if not user:
                    self._send_json(401, {"error": msg("unauthorized", lang)})
                    return
                if user.get("role") != "admin":
                    self._send_json(403, {"error": "Admin role required"})
                    return
                status, body = criteria_service.create_criterion(conn, payload, lang)
                self._send_json(status, body)
                return

            if path == "/api/universities":
                if not user:
                    self._send_json(401, {"error": msg("unauthorized", lang)})
                    return
                if user.get("role") != "admin":
                    self._send_json(403, {"error": "Admin role required"})
                    return
                status, body = university_service.create_university(conn, payload, lang)
                self._send_json(status, body)
                return

            if path == "/api/search":
                status, body = search_bridge.run_c_search(conn, payload, lang, user)
                self._send_json(status, body)
                return

            if path == "/api/sponsored":
                status, body = sponsor_service.sponsored(conn, payload, lang, user)
                self._send_json(status, body)
                return

            if path == "/api/sponsored/click":
                status, body = sponsor_service.record_click(conn, payload, lang)
                self._send_json(status, body)
                return

            if path == "/api/wishlist":
                if not user:
                    self._send_json(401, {"error": msg("unauthorized", lang)})
                    return
                status, body = wishlist_service.add_to_wishlist(conn, int(user["id"]), payload, lang)
                self._send_json(status, body)
                return

            if path == "/api/wishlist/merge":
                if not user:
                    self._send_json(401, {"error": msg("unauthorized", lang)})
                    return
                status, body = wishlist_service.merge_wishlist(conn, int(user["id"]), payload, lang)
                self._send_json(status, body)
                return

            if path == "/api/gov/parcoursup/sync":
                if not user:
                    self._send_json(401, {"error": msg("unauthorized", lang)})
                    return
                if user.get("role") != "admin":
                    self._send_json(403, {"error": "Admin role required"})
                    return
                try:
                    summary = gov_api_service.sync_all_parcoursup_datasets(conn, lang=lang)
                except requests.RequestException:
                    self._send_json(502, {"error": "Upstream sync failed"})
                    return
                self._send_json(200, {"status": "synced", **summary})
                return

            if path == "/api/tutor/advice":
                status, body = ai_tutor.advise(conn, user, payload, lang)
                self._send_json(status, body)
                return

            result = school_api.handle(conn, "POST", path, query, payload, user, lang)
            if result:
                self._send_json(*result)
                return

            self._send_json(404, {"error": msg("not_found", lang)})

    def do_PUT(self) -> None:
        parsed = urlparse(self.path)
        query = parse_qs(parsed.query)
        token = auth.extract_bearer_token(self.headers)

        with db.get_connection(self.db_path) as conn:
            user = auth.get_user_by_token(conn, token)
            lang = resolve_lang(query, self.headers, user)
            if not user:
                self._send_json(401, {"error": msg("unauthorized", lang)})
                return
            payload = self._read_json()
            if payload is None:
                self._send_json(400, {"error": msg("invalid_json", lang)})
                return

            if parsed.path == "/api/preferences":
                status, body = criteria_service.save_user_preferences(conn, int(user["id"]), payload, lang)
                self._send_json(status, body)
                return

            if parsed.path == "/api/auth/me":
                status, body = auth.update_profile(conn, int(user["id"]), payload, lang)
                self._send_json(status, body)
                return

            if parsed.path == "/api/auth/password":
                status, body = auth.change_password(conn, int(user["id"]), token, payload, lang)
                self._send_json(status, body)
                return

            result = school_api.handle(conn, "PUT", parsed.path, query, payload, user, lang)
            if result:
                self._send_json(*result)
                return

            self._send_json(404, {"error": msg("not_found", lang)})


    def do_DELETE(self) -> None:
        parsed = urlparse(self.path)
        path = parsed.path
        query = parse_qs(parsed.query)
        token = auth.extract_bearer_token(self.headers)

        with db.get_connection(self.db_path) as conn:
            user = auth.get_user_by_token(conn, token)
            lang = resolve_lang(query, self.headers, user)
            if not user:
                self._send_json(401, {"error": msg("unauthorized", lang)})
                return

            if path == "/api/auth/me":
                payload = self._read_json()
                if payload is None:
                    self._send_json(400, {"error": msg("invalid_json", lang)})
                    return
                status, body = auth.delete_account(conn, int(user["id"]), payload, lang)
                self._send_json(status, body)
                return

            if path.startswith("/api/wishlist/"):
                raw_id = path.removeprefix("/api/wishlist/").strip("/")
                if not raw_id.isdigit():
                    self._send_json(404, {"error": msg("not_found", lang)})
                    return
                status, body = wishlist_service.remove_from_wishlist(conn, int(user["id"]), int(raw_id), lang)
                self._send_json(status, body)
                return

            if path.startswith("/api/universities/"):
                if user.get("role") != "admin":
                    self._send_json(403, {"error": "Admin role required"})
                    return
                raw_id = path.removeprefix("/api/universities/").strip("/")
                if not raw_id.isdigit():
                    self._send_json(404, {"error": msg("not_found", lang)})
                    return
                status, body = admin_service.delete_university(conn, int(raw_id), lang)
                self._send_json(status, body)
                return

            self._send_json(404, {"error": msg("not_found", lang)})

    def do_PATCH(self) -> None:
        parsed = urlparse(self.path)
        path = parsed.path
        query = parse_qs(parsed.query)
        token = auth.extract_bearer_token(self.headers)

        with db.get_connection(self.db_path) as conn:
            user = auth.get_user_by_token(conn, token)
            lang = resolve_lang(query, self.headers, user)
            if not user:
                self._send_json(401, {"error": msg("unauthorized", lang)})
                return
            if user.get("role") != "admin":
                self._send_json(403, {"error": "Admin role required"})
                return
            payload = self._read_json()
            if payload is None:
                self._send_json(400, {"error": msg("invalid_json", lang)})
                return

            if path.startswith("/api/admin/users/"):
                raw_id = path.removeprefix("/api/admin/users/").strip("/")
                if not raw_id.isdigit():
                    self._send_json(404, {"error": msg("not_found", lang)})
                    return
                status, body = admin_service.update_user_role(
                    conn,
                    target_user_id=int(raw_id),
                    new_role=payload.get("role", ""),
                    actor_user_id=int(user["id"]),
                    lang=lang,
                )
                self._send_json(status, body)
                return

            self._send_json(404, {"error": msg("not_found", lang)})

def create_server(
    host: str = config.HOST,
    port: int = config.PORT,
    db_path: Optional[str] = None,
    seed_universities: bool = False,
) -> ThreadingHTTPServer:
    """Initialize SQLite + C engine and return a configured HTTP server.

    ``seed_universities`` loads the curated demo universities and the EU
    higher-education register; ``main()`` turns it on, tests keep it off for a
    small deterministic database.
    """
    db.init_db(db_path, seed_universities=seed_universities)
    search_bridge.load_c_engine()
    places.get_gazetteer()  # load the ~59k-town gazetteer now so the first request is not slow

    class BoundHandler(UniSupRequestHandler):
        pass

    BoundHandler.db_path = db_path
    return _UniSupHTTPServer((host, port), BoundHandler)


def main() -> None:
    config.load_dotenv()
    server = create_server(seed_universities=True)
    admin_email = os.environ.get("UNISUP_ADMIN_EMAIL", "").strip()
    admin_password = os.environ.get("UNISUP_ADMIN_PASSWORD", "")
    if admin_email and admin_password:
        with db.get_connection() as conn:
            admin_service.ensure_admin_user(conn, admin_email, admin_password)
    host, port = server.server_address
    print(f"UniSup server listening on http://{host}:{port}")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
