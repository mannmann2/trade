"""Config loaded from environment + .env."""
import os
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent
load_dotenv(ROOT / ".env")

def _env(name: str, default: str = "") -> str:
    """Strip whitespace and matched surrounding quotes — common .env mistakes."""
    v = os.getenv(name, default) or default
    v = v.strip()
    if len(v) >= 2 and v[0] == v[-1] and v[0] in ('"', "'"):
        v = v[1:-1].strip()
    return v


DASH_PASSWORD       = _env("DASH_PASSWORD")
T212_API_KEY        = _env("T212_API_KEY")
ANTHROPIC_API_KEY   = _env("ANTHROPIC_API_KEY")
OPENFIGI_API_KEY    = _env("OPENFIGI_API_KEY")
CONGRESS_API_KEY    = _env("CONGRESS_API_KEY")

RESEARCH_MODEL_DAILY = os.getenv("RESEARCH_MODEL_DAILY", "claude-sonnet-4-6")
RESEARCH_MODEL_ONDEMAND = os.getenv("RESEARCH_MODEL_ONDEMAND", "claude-opus-4-7")

DB_PATH = Path(os.getenv("TRADE_DB") or ROOT / "trade.db")

T212_HOST = "https://live.trading212.com"
