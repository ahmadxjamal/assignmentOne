"""Application settings and environment configuration for DayTrip."""

from __future__ import annotations

import os
from pathlib import Path

from dotenv import load_dotenv, set_key

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_ENV_PATH = PROJECT_ROOT / ".env"

# Load local .env if present (does not overwrite already exported env vars unless overridden).
load_dotenv(dotenv_path=DEFAULT_ENV_PATH, override=False)

# Approved API base URLs
OPEN_METEO_GEOCODING_URL = "https://geocoding-api.open-meteo.com/v1/search"
OPEN_METEO_FORECAST_URL = "https://api.open-meteo.com/v1/forecast"

ORS_BASE_URL = "https://api.heigit.org"
ORS_GEOCODE_ENDPOINT = "/pelias/v1/search"
ORS_POI_ENDPOINT = "/openpoiservice/v0/pois"
ORS_DIRECTIONS_ENDPOINT_TEMPLATE = "/openrouteservice/v2/directions/{profile}/json"

FRANKFURTER_BASE_URL = "https://api.frankfurter.dev/v2"
FRANKFURTER_CURRENCIES_URL = f"{FRANKFURTER_BASE_URL}/currencies"
FRANKFURTER_RATES_URL = f"{FRANKFURTER_BASE_URL}/rates"

DEFAULT_TIMEOUT_SECONDS = 12
ORS_ENV_VAR = "OPENROUTESERVICE_API_KEY"
PLACEHOLDER_KEYS = {"", "your_key_here", "your_api_key_here"}


def _get_session_state_key() -> str | None:
    """Safely read the ORS key from Streamlit session_state if running in Streamlit."""
    try:
        import streamlit as st
        from streamlit.runtime.scriptrunner import get_script_run_ctx

        if get_script_run_ctx() is not None:
            val = st.session_state.get("ors_api_key")
            if isinstance(val, str):
                return val.strip()
    except Exception:
        pass
    return None


def _set_session_state_key(api_key: str) -> None:
    """Safely store the ORS key in Streamlit session_state if running in Streamlit."""
    try:
        import streamlit as st
        from streamlit.runtime.scriptrunner import get_script_run_ctx

        if get_script_run_ctx() is not None:
            st.session_state["ors_api_key"] = api_key
    except Exception:
        pass


def get_ors_api_key() -> str:
    """Return the active openrouteservice API key or an empty string if unconfigured."""
    session_val = _get_session_state_key()
    if session_val is not None:
        cleaned = session_val.strip()
        return "" if cleaned.lower() in PLACEHOLDER_KEYS else cleaned

    env_val = os.getenv(ORS_ENV_VAR, "").strip()
    return "" if env_val.lower() in PLACEHOLDER_KEYS else env_val


def is_ors_key_configured(api_key: str | None = None) -> bool:
    """Return True if a non-placeholder openrouteservice API key is available."""
    key = get_ors_api_key() if api_key is None else api_key.strip()
    return bool(key) and key.lower() not in PLACEHOLDER_KEYS


def mask_api_key(api_key: str) -> str:
    """Return a masked representation of an API key for safe UI/log display."""
    cleaned = api_key.strip()
    if not cleaned or cleaned.lower() in PLACEHOLDER_KEYS:
        return "Not configured"
    if len(cleaned) <= 8:
        return "*" * len(cleaned)
    return f"{'*' * 8}{cleaned[-4:]}"


def save_ors_api_key(api_key: str, env_path: Path | None = None) -> None:
    """Persist the openrouteservice API key to .env and update runtime state."""
    cleaned = api_key.strip()
    target_env = env_path or DEFAULT_ENV_PATH

    if not target_env.exists():
        target_env.write_text("", encoding="utf-8")

    set_key(str(target_env), ORS_ENV_VAR, cleaned)
    os.environ[ORS_ENV_VAR] = cleaned
    _set_session_state_key(cleaned)
