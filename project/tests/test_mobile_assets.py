"""The phone layout ships as two static files that index.html must load."""

import os
from pathlib import Path
import sys
import tempfile
import threading
import unittest
from urllib.request import urlopen

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from project.server.main import create_server

CLIENT_DIR = REPO_ROOT / "project" / "client"


class MobileAssetsTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls._tmp = tempfile.TemporaryDirectory()
        cls.server = create_server(host="127.0.0.1", port=0, db_path=os.path.join(cls._tmp.name, "m.db"))
        host, port = cls.server.server_address
        cls.base_url = f"http://{host}:{port}"
        cls.thread = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()

    @classmethod
    def tearDownClass(cls) -> None:
        cls.server.shutdown()
        cls.server.server_close()
        cls.thread.join(timeout=5)
        cls._tmp.cleanup()

    def test_index_loads_the_phone_assets_after_the_base_styles(self) -> None:
        html = (CLIENT_DIR / "index.html").read_text(encoding="utf-8")
        self.assertLess(html.index("/css/theme.css"), html.index("/css/mobile.css"))
        self.assertIn("/js/mobile.js", html)

    def test_viewport_keeps_pinch_zoom_available(self) -> None:
        html = (CLIENT_DIR / "index.html").read_text(encoding="utf-8")
        viewport = next(line for line in html.splitlines() if 'name="viewport"' in line)
        self.assertIn("width=device-width", viewport)
        self.assertNotIn("user-scalable=no", viewport)
        self.assertNotIn("maximum-scale", viewport)

    def test_assets_are_served(self) -> None:
        for path, content_type in (("/css/mobile.css", "text/css"), ("/js/mobile.js", "javascript")):
            with urlopen(f"{self.base_url}{path}") as resp:
                self.assertEqual(resp.status, 200)
                self.assertIn(content_type, resp.headers.get("Content-Type", ""))
                self.assertGreater(len(resp.read()), 200)

    def test_card_layout_only_applies_to_phones(self) -> None:
        css = (CLIENT_DIR / "css" / "mobile.css").read_text(encoding="utf-8")
        before_phone_block = css.split("@media (max-width: 767px)")[0]
        self.assertNotIn(".results-table", before_phone_block)


if __name__ == "__main__":
    unittest.main()
