"""API request logger with automatic credential sanitization for the API Inspector."""

from __future__ import annotations

from copy import deepcopy
from datetime import datetime
from typing import Any
from urllib.parse import parse_qsl, urlencode, urlparse, urlunparse

SENSITIVE_HEADER_NAMES = {
    "authorization",
    "x-api-key",
    "api-key",
    "proxy-authorization",
    "cookie",
    "set-cookie",
}

SENSITIVE_PARAM_TOKENS = ("key", "token", "secret", "auth", "password")
REDACTED_VALUE = "***REDACTED***"
MAX_LOG_ENTRIES = 200

_MEMORY_LOGS: list[dict[str, Any]] = []


def _in_streamlit_session() -> bool:
    """Return True when running inside an active Streamlit script context."""
    try:
        from streamlit.runtime.scriptrunner import get_script_run_ctx

        return get_script_run_ctx() is not None
    except Exception:
        return False


def _get_log_store() -> list[dict[str, Any]]:
    """Return the backing list for API logs (Streamlit session_state or memory fallback)."""
    if _in_streamlit_session():
        import streamlit as st

        if "api_logs" not in st.session_state or not isinstance(st.session_state["api_logs"], list):
            st.session_state["api_logs"] = []
        return st.session_state["api_logs"]
    return _MEMORY_LOGS


def sanitize_headers(headers: dict[str, Any] | None) -> dict[str, Any]:
    """Mask sensitive HTTP headers such as Authorization before storing logs."""
    if not headers:
        return {}
    sanitized: dict[str, Any] = {}
    for key, value in headers.items():
        if str(key).strip().lower() in SENSITIVE_HEADER_NAMES:
            sanitized[key] = REDACTED_VALUE
        else:
            sanitized[key] = value
    return sanitized


def sanitize_params(params: dict[str, Any] | None) -> dict[str, Any]:
    """Mask any query parameter whose name looks like a credential."""
    if not params:
        return {}
    sanitized: dict[str, Any] = {}
    for key, value in params.items():
        lowered = str(key).strip().lower()
        if any(token in lowered for token in SENSITIVE_PARAM_TOKENS):
            sanitized[key] = REDACTED_VALUE
        else:
            sanitized[key] = value
    return sanitized


def sanitize_url(url: str, secrets: list[str] | None = None) -> str:
    """Redact sensitive query parameters and any literal secret substrings in a URL."""
    cleaned_url = sanitize_text(url, secrets)
    try:
        parsed = urlparse(cleaned_url)
        if not parsed.query:
            return cleaned_url
        pairs = parse_qsl(parsed.query, keep_blank_values=True)
        safe_pairs = []
        for k, v in pairs:
            if any(token in k.lower() for token in SENSITIVE_PARAM_TOKENS):
                safe_pairs.append((k, REDACTED_VALUE))
            else:
                safe_pairs.append((k, v))
        return urlunparse(parsed._replace(query=urlencode(safe_pairs)))
    except Exception:
        return cleaned_url


def sanitize_text(text: str | None, secrets: list[str] | None = None) -> str:
    """Remove any known secret values from arbitrary text strings."""
    if text is None:
        return ""
    result = str(text)
    for secret in secrets or []:
        if secret and len(secret) >= 4:
            result = result.replace(secret, REDACTED_VALUE)
    return result


def record_api_log(
    *,
    provider: str,
    method: str,
    endpoint: str,
    full_url: str,
    query_params: dict[str, Any] | None,
    request_body: Any,
    request_headers: dict[str, Any] | None,
    status_code: int | None,
    response_time_ms: float,
    response_json: Any,
    error_message: str | None,
    secrets: list[str] | None = None,
) -> dict[str, Any]:
    """Create a sanitized API log entry and append it to the active log store."""
    store = _get_log_store()
    entry_id = (store[-1]["id"] + 1) if store else 1

    entry: dict[str, Any] = {
        "id": entry_id,
        "provider": provider,
        "method": method.upper(),
        "endpoint": endpoint,
        "full_url": sanitize_url(full_url, secrets),
        "query_params": sanitize_params(query_params),
        "request_body": deepcopy(request_body) if request_body is not None else None,
        "request_headers": sanitize_headers(request_headers),
        "status_code": status_code,
        "response_time_ms": round(float(response_time_ms), 2),
        "request_time": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "response_json": deepcopy(response_json) if response_json is not None else None,
        "error_message": sanitize_text(error_message, secrets) if error_message else None,
    }

    store.append(entry)
    if len(store) > MAX_LOG_ENTRIES:
        del store[:-MAX_LOG_ENTRIES]
    return entry


def get_api_logs() -> list[dict[str, Any]]:
    """Return recorded API logs ordered from newest to oldest."""
    return list(reversed(_get_log_store()))


def clear_api_logs() -> None:
    """Clear all recorded API logs."""
    _get_log_store().clear()
