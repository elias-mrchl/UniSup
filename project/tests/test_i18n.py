"""Tests for 24-language EU translations (frontend i18n.js and backend i18n.py)."""

import json
from pathlib import Path
import re
import shutil
import subprocess
import sys
import unittest

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from project.server import config, i18n

I18N_JS = REPO_ROOT / "project" / "client" / "js" / "i18n.js"
PLACEHOLDER_RE = re.compile(r"\{[a-zA-Z0-9_]+\}")


def load_frontend_i18n() -> tuple[list[dict], dict[str, dict[str, str]]]:
    node = shutil.which("node")
    if node:
        script = (
            "const fs=require('fs'),w={};"
            "new Function('window','globalThis',fs.readFileSync(process.argv[1],'utf8'))(w,w);"
            "process.stdout.write(JSON.stringify({langs:w.UNISUP_EU_LANGS,dict:w.UNISUP_I18N}));"
        )
        res = subprocess.run([node, "-e", script, str(I18N_JS)], capture_output=True, text=True, check=True)
        parsed = json.loads(res.stdout)
        return parsed["langs"], parsed["dict"]

    text = I18N_JS.read_text(encoding="utf-8")
    langs = [
        {"code": m.group(1), "label": m.group(2)}
        for m in re.finditer(r'\{\s*code:\s*"([a-z]{2})",\s*label:\s*"([^"]+)"\s*\}', text)
    ]
    blocks: dict[str, dict[str, str]] = {}
    current = None
    for line in text.splitlines():
        start = re.match(r"^  ([a-z]{2}): \{$", line)
        if start:
            current = start.group(1)
            blocks[current] = {}
            continue
        if current and line == "  },":
            current = None
            continue
        if current:
            kv = re.match(r'^    ([a-zA-Z0-9_]+): ("(?:\\.|[^"\\])*"),?$', line)
            if kv:
                blocks[current][kv.group(1)] = json.loads(kv.group(2))
    return langs, blocks


class BackendI18nTest(unittest.TestCase):
    def test_all_24_eu_languages_registered(self) -> None:
        self.assertEqual(len(config.SUPPORTED_LANGS), 24)
        self.assertEqual(set(i18n.MESSAGES.keys()), set(config.SUPPORTED_LANGS))

    def test_all_backend_languages_complete(self) -> None:
        en_keys = set(i18n.MESSAGES["en"].keys())
        for lang in config.SUPPORTED_LANGS:
            bucket = i18n.MESSAGES[lang]
            self.assertEqual(set(bucket.keys()), en_keys, lang)
            for k, val in bucket.items():
                self.assertTrue(isinstance(val, str) and val.strip(), f"{lang}.{k}")
                if lang != "en":
                    self.assertNotEqual(val, i18n.MESSAGES["en"][k], f"{lang}.{k}")

    def test_normalize_lang_basic(self) -> None:
        self.assertEqual(i18n.normalize_lang("fr-FR,fr;q=0.9"), "fr")
        self.assertEqual(i18n.normalize_lang("DE"), "de")
        self.assertEqual(i18n.normalize_lang("el-GR"), "el")

    def test_normalize_lang_edge_cases(self) -> None:
        self.assertEqual(i18n.normalize_lang(None), "en")
        self.assertEqual(i18n.normalize_lang(""), "en")
        self.assertEqual(i18n.normalize_lang("ja-JP"), "en")
        self.assertEqual(i18n.normalize_lang("  MT-mt "), "mt")

    def test_resolve_lang_precedence(self) -> None:
        self.assertEqual(i18n.resolve_lang({"lang": ["pl"]}, {"Accept-Language": "de"}, {"preferred_lang": "fr"}), "pl")
        self.assertEqual(i18n.resolve_lang({}, {"Accept-Language": "de"}, {"preferred_lang": "it"}), "it")
        self.assertEqual(i18n.resolve_lang({}, {"Accept-Language": "hu-HU,hu;q=0.8"}), "hu")
        self.assertEqual(i18n.resolve_lang({}, {"accept-language": "sv"}), "sv")
        self.assertEqual(i18n.resolve_lang({}, {}), "en")

    def test_msg_returns_localized_text(self) -> None:
        for lang in config.SUPPORTED_LANGS:
            val = i18n.msg("invalid_login", lang)
            self.assertTrue(val and val != "invalid_login", lang)
        self.assertEqual(i18n.msg("invalid_login", "zz"), i18n.MESSAGES["en"]["invalid_login"])
        self.assertEqual(i18n.msg("unknown_key_xyz", "fr"), "unknown_key_xyz")

    def test_pick_localized_reads_target_field_and_falls_back(self) -> None:
        row = {"name_en": "Engineering", "name_fr": "", "name_de": "Ingenieurwesen"}
        self.assertEqual(i18n.pick_localized(row, "name", "de"), "Ingenieurwesen")
        self.assertEqual(i18n.pick_localized(row, "name", "fr"), "Engineering")
        self.assertEqual(i18n.pick_localized(row, "name", "pl"), "Engineering")


class FrontendI18nTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.langs, cls.dicts = load_frontend_i18n()

    def test_lists_all_24_eu_languages(self) -> None:
        codes = [entry["code"] for entry in self.langs]
        self.assertEqual(len(codes), 24)
        self.assertEqual(set(codes), set(config.SUPPORTED_LANGS))

    def test_all_languages_reach_100_percent_coverage(self) -> None:
        en_keys = set(self.dicts["en"].keys())
        self.assertGreaterEqual(len(en_keys), 170)
        for code in config.SUPPORTED_LANGS:
            bucket = self.dicts[code]
            coverage = len(en_keys & set(bucket.keys())) / len(en_keys)
            self.assertGreaterEqual(coverage, 0.70, f"{code} below 70%")
            self.assertEqual(set(bucket.keys()), en_keys, f"{code} key mismatch")
            for k, val in bucket.items():
                self.assertTrue(isinstance(val, str) and val.strip(), f"{code}.{k}")

    def test_placeholders_match_english_reference(self) -> None:
        en = self.dicts["en"]
        for code in config.SUPPORTED_LANGS:
            for k, en_val in en.items():
                expected = sorted(PLACEHOLDER_RE.findall(en_val))
                actual = sorted(PLACEHOLDER_RE.findall(self.dicts[code][k]))
                self.assertEqual(actual, expected, f"{code}.{k}")

    def test_index_html_keys_exist_in_all_languages(self) -> None:
        html = (REPO_ROOT / "project" / "client" / "index.html").read_text(encoding="utf-8")
        used = set(re.findall(r'data-i18n="([^"]+)"', html))
        self.assertTrue(used)
        for code in config.SUPPORTED_LANGS:
            missing = used - set(self.dicts[code].keys())
            self.assertFalse(missing, f"{code} missing index.html keys: {missing}")

    def test_app_js_keys_and_flags_cover_all_languages(self) -> None:
        app = (REPO_ROOT / "project" / "client" / "js" / "app.js").read_text(encoding="utf-8")
        used = set(re.findall(r'\bt\(["\']([a-zA-Z0-9_]+)["\']', app)) - {"sug_band_"}
        self.assertTrue(used)
        for code in config.SUPPORTED_LANGS:
            missing = used - set(self.dicts[code].keys())
            self.assertFalse(missing, f"{code} missing app.js keys: {missing}")
        flags = set(re.findall(r"^\s+([a-z]{2}):\s*'<", app, flags=re.M))
        self.assertEqual(flags, set(config.SUPPORTED_LANGS))


if __name__ == "__main__":
    unittest.main()
