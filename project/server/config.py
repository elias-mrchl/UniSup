"""Runtime configuration for UniSup backend."""

import os
from pathlib import Path
from typing import Optional

PROJECT_ROOT = Path(__file__).resolve().parent.parent
SERVER_DIR = Path(__file__).resolve().parent
CLIENT_DIR = PROJECT_ROOT / "client"
BUILD_DIR = PROJECT_ROOT / "build"
DATA_DIR = PROJECT_ROOT / "data"

DEFAULT_DB_PATH = str(DATA_DIR / "unisup.db")
DB_PATH = os.environ.get("UNISUP_DB_PATH", DEFAULT_DB_PATH)
C_LIB_PATH = os.environ.get(
    "UNISUP_C_LIB_PATH",
    str(BUILD_DIR / "libunisup_search.so"),
)

HOST = os.environ.get("UNISUP_HOST", "127.0.0.1")
PORT = int(os.environ.get("UNISUP_PORT", "8000"))
CORS_ORIGIN = os.environ.get("UNISUP_CORS_ORIGIN", "").strip()
TOKEN_TTL_SECONDS = int(os.environ.get("UNISUP_TOKEN_TTL", str(7 * 24 * 3600)))
# Used by demo_seed.py (feat/n3-front): set UNISUP_DEMO_DATA=0 to disable demo data there.
DEMO_DATA = os.environ.get("UNISUP_DEMO_DATA", "1").lower() not in ("0", "false", "no")
# OPENROUTER_API_KEY and OPENROUTER_MODEL are read per request, so a .env loaded by main() is enough.
# Without a key the tutor answers in stub mode.
DEFAULT_OPENROUTER_MODEL = "openai/gpt-4o-mini"
DEFAULT_LANG = "en"
SUPPORTED_LANGS = (
    "bg", "cs", "da", "de", "el", "en", "es", "et",
    "fi", "fr", "ga", "hr", "hu", "it", "lt", "lv",
    "mt", "nl", "pl", "pt", "ro", "sk", "sl", "sv",
)



def _parse_dotenv_line(raw_line: str) -> Optional[tuple[str, str]]:
    line = raw_line.strip()
    if line.startswith("export "):
        line = line[len("export "):].lstrip()
    if not line or line.startswith("#") or "=" not in line:
        return None
    name, val = line.split("=", 1)
    name, val = name.strip(), val.strip()
    if len(val) >= 2 and val[0] == val[-1] and val[0] in "\"'":
        val = val[1:-1]
    return (name, val) if name and val else None


def load_dotenv() -> None:
    """Copy KEY=value lines from .env (repo root, then project/) into os.environ.

    Variables already set in the shell win, so `export OPENROUTER_API_KEY=...` still overrides the file.
    """
    for path in (PROJECT_ROOT.parent / ".env", PROJECT_ROOT / ".env"):
        if not path.is_file():
            continue
        for line in path.read_text(encoding="utf-8").splitlines():
            parsed = _parse_dotenv_line(line)
            if parsed and not os.environ.get(parsed[0]):
                os.environ[parsed[0]] = parsed[1]
