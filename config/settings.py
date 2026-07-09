from pathlib import Path


KALSHI_BASE_URL = "https://external-api.kalshi.com/trade-api/v2"
KALSHI_SERIES_TICKER = "KXWCMENTION"
DISPLAY_TIMEZONE = "America/New_York"
LIVE_DATA_FRESH_SECONDS = 60
LIVE_DATA_WARNING_SECONDS = 300
LIVE_DATA_CACHE_TTL_SECONDS = 30

PROJECT_ROOT = Path(__file__).resolve().parents[1]
RAW_DATA_DIR = PROJECT_ROOT / "data" / "raw"
PROCESSED_DATA_DIR = PROJECT_ROOT / "data" / "processed"
CACHE_DATA_DIR = PROJECT_ROOT / "data" / "cache"
SYNC_LOCK_PATH = CACHE_DATA_DIR / "mentionbook_sync.lock"
SYNC_STATE_PATH = PROCESSED_DATA_DIR / "sync_state.json"
