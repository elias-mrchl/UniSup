"""The visual identity ships as one stylesheet loaded last and defaults to the dark theme."""

from pathlib import Path
import unittest

CLIENT = Path(__file__).resolve().parents[1] / "client"


class BrandAssetsTest(unittest.TestCase):
    def setUp(self) -> None:
        self.html = (CLIENT / "index.html").read_text(encoding="utf-8")

    def test_brand_css_is_the_last_stylesheet(self) -> None:
        sheets = [line for line in self.html.splitlines() if 'rel="stylesheet" href="/css/' in line]
        self.assertIn("/css/brand.css", sheets[-1])

    def test_dark_is_the_default_theme_and_light_stays_available(self) -> None:
        self.assertIn('=== "light" ? "light" : "dark"', self.html)
        theme_js = (CLIENT / "js" / "theme.js").read_text(encoding="utf-8")
        self.assertIn('mode === "light" ? "light" : "dark"', theme_js)
        css = (CLIENT / "css" / "brand.css").read_text(encoding="utf-8")
        self.assertIn(':root[data-theme="dark"]', css)
        self.assertIn(':root[data-theme="light"]', css)

    def test_animations_can_be_switched_off(self) -> None:
        self.assertIn("/js/brand.js", self.html)
        self.assertIn('data-motion="off"', (CLIENT / "css" / "brand.css").read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
