"""Build the C search engine on first start so the server works from a fresh clone."""

from pathlib import Path
import shutil
import subprocess

from . import config

C_ENGINE_DIR = config.PROJECT_ROOT / "c_engine"


def ensure_c_engine_built() -> bool:
    """Compile libunisup_search.so with make if it is missing. Returns True if present."""
    lib_path = Path(config.C_LIB_PATH)
    if lib_path.exists():
        return True
    if shutil.which("make") is None or shutil.which("gcc") is None:
        print("C engine not built and make/gcc not found: search falls back to SQL listing.")
        return False
    result = subprocess.run(
        ["make", "-C", str(C_ENGINE_DIR)],
        capture_output=True,
        text=True,
        check=False,
    )
    if result.returncode != 0:
        print("C engine build failed:\n" + result.stderr.strip())
    return lib_path.exists()
