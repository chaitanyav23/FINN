"""Application configuration and path resolution for local and serverless runtimes."""
from __future__ import annotations

import os
import tempfile
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data"
SEEDS_DIR = DATA_DIR / "seeds"
CACHE_DIR = BASE_DIR / ".cache"
PDF_CACHE_DIR = CACHE_DIR / "pdfs"

DEFAULT_DB_PATH = Path(os.getenv("FINN_DB_PATH", str(DATA_DIR / "finn.db")))
if not DEFAULT_DB_PATH.is_absolute():
    DEFAULT_DB_PATH = (BASE_DIR / DEFAULT_DB_PATH).resolve()

LIVE_CACHE_DB_PATH = Path(tempfile.gettempdir()) / "finn_live_cache.db"
DEFAULT_OWNER_ID = os.getenv("FINN_OWNER_ID", "investor_demo_01")
HTTP_TIMEOUT_SEC = float(os.getenv("FINN_HTTP_TIMEOUT_SEC", "8"))

USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
    "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
)

SNAPSHOT_FALLBACK_TIME = "2026-12-17T02:15:00+05:30"
