"""Shared HTTP request helper used by all DayTrip API service modules."""

from __future__ import annotations

import json
import time
from dataclasses import dataclass
from typing import Any
from urllib.parse import urlencode, urlparse

import requests

from config.settings import DEFAULT_TIMEOUT_SECONDS
from utils.api_logger import record_api_log, sanitize_text


@dataclass
class ApiResult:
    """Standardized result wrapper returned by all API service calls."""

    ok: bool
    data: Any
    status_code: int | None = None
    error: str | None = None
    response_time_ms: float = 0.0


def _extract_error_detail(payload: Any) -> str:
    """Extract a concise error description from common REST JSON error payloads."""
    if isinstance(payload, dict):
        for key in ("error", "message", "reason", "detail"):
            val = payload.get(key)
            if isinstance(val, str) and val.strip():
                return val.strip()
            if isinstance(val, dict):
                nested = val.get("message") or val.get("error")
                if isinstance(nested, str) and nested.strip():
                    return nested.strip()
    return ""


def _build_http_error_message(provider: str, status_code: int, payload: Any) -> str:
    """Map HTTP status codes (400, 401, 403, 404, 429, 5xx) to clear messages."""
    detail = _extract_error_detail(payload)
    suffix = f" ({detail})" if detail else ""

    if status_code == 400:
        return f"Bad Request (400): {provider} rejected the request parameters{suffix}."
    if status_code == 401:
        return f"Unauthorized (401): Missing or invalid API key for {provider}{suffix}."
    if status_code == 403:
        return f"Forbidden (403): Access denied by {provider}. Check your API key or permissions{suffix}."
    if status_code == 404:
        return f"Not Found (404): Requested resource was not found on {provider}{suffix}."
    if status_code == 429:
        return f"Too Many Requests (429): Rate limit exceeded for {provider}. Please wait and try again{suffix}."
    if 500 <= status_code < 600:
        return f"Server Error ({status_code}): {provider} is temporarily unavailable{suffix}."
    return f"HTTP Error ({status_code}) from {provider}{suffix}."


def _build_full_url(url: str, params: dict[str, Any] | None) -> str:
    """Construct the request URL including query parameters for Inspector visibility."""
    if not params:
        return url
    filtered = {k: v for k, v in params.items() if v is not None}
    if not filtered:
        return url
    separator = "&" if "?" in url else "?"
    return f"{url}{separator}{urlencode(filtered, doseq=True)}"


def _log_and_return(
    *,
    ok: bool,
    data: Any,
    provider: str,
    method: str,
    endpoint: str,
    full_url: str,
    params: dict[str, Any] | None,
    json_body: Any,
    headers: dict[str, str] | None,
    status_code: int | None,
    elapsed_ms: float,
    logged_json: Any,
    error: str | None,
    secrets: list[str],
) -> ApiResult:
    """Record the request in the API Inspector log and return an ApiResult."""
    safe_error = sanitize_text(error, secrets) if error else None
    record_api_log(
        provider=provider,
        method=method,
        endpoint=endpoint,
        full_url=full_url,
        query_params=params,
        request_body=json_body,
        request_headers=headers,
        status_code=status_code,
        response_time_ms=elapsed_ms,
        response_json=logged_json,
        error_message=safe_error,
        secrets=secrets,
    )
    return ApiResult(
        ok=ok,
        data=data,
        status_code=status_code,
        error=safe_error,
        response_time_ms=round(elapsed_ms, 2),
    )


def make_request(
    provider: str,
    method: str,
    url: str,
    *,
    params: dict[str, Any] | None = None,
    json_body: Any = None,
    headers: dict[str, str] | None = None,
    timeout: int = DEFAULT_TIMEOUT_SECONDS,
    requester: Any = None,
) -> ApiResult:
    """Execute an HTTP request, handle errors safely, and log it to the API Inspector."""
    method_upper = method.upper()
    endpoint = urlparse(url).path or "/"
    full_url = _build_full_url(url, params)
    secrets = [
        headers[k]
        for k in (headers or {})
        if k.lower() in {"authorization", "x-api-key", "api-key"} and headers[k]
    ]

    http_call = requester or requests.request
    start = time.perf_counter()

    try:
        response = http_call(
            method=method_upper,
            url=url,
            params=params,
            json=json_body,
            headers=headers,
            timeout=timeout,
        )
    except requests.exceptions.Timeout:
        elapsed_ms = (time.perf_counter() - start) * 1000
        return _log_and_return(
            ok=False,
            data=None,
            provider=provider,
            method=method_upper,
            endpoint=endpoint,
            full_url=full_url,
            params=params,
            json_body=json_body,
            headers=headers,
            status_code=None,
            elapsed_ms=elapsed_ms,
            logged_json=None,
            error=f"Request timed out after {timeout} seconds while contacting {provider}.",
            secrets=secrets,
        )
    except requests.exceptions.ConnectionError:
        elapsed_ms = (time.perf_counter() - start) * 1000
        return _log_and_return(
            ok=False,
            data=None,
            provider=provider,
            method=method_upper,
            endpoint=endpoint,
            full_url=full_url,
            params=params,
            json_body=json_body,
            headers=headers,
            status_code=None,
            elapsed_ms=elapsed_ms,
            logged_json=None,
            error=f"Network connection failed while contacting {provider}. Please verify your internet connection.",
            secrets=secrets,
        )
    except requests.exceptions.RequestException as exc:
        elapsed_ms = (time.perf_counter() - start) * 1000
        return _log_and_return(
            ok=False,
            data=None,
            provider=provider,
            method=method_upper,
            endpoint=endpoint,
            full_url=full_url,
            params=params,
            json_body=json_body,
            headers=headers,
            status_code=None,
            elapsed_ms=elapsed_ms,
            logged_json=None,
            error=f"HTTP request failed for {provider}: {exc}",
            secrets=secrets,
        )

    elapsed_ms = (time.perf_counter() - start) * 1000
    status_code = response.status_code
    actual_url = getattr(response, "url", None) or full_url

    parsed_json: Any = None
    json_error: str | None = None
    try:
        parsed_json = response.json()
    except (json.JSONDecodeError, ValueError):
        json_error = f"Invalid JSON response received from {provider} (HTTP {status_code})."

    if status_code >= 400:
        return _log_and_return(
            ok=False,
            data=parsed_json,
            provider=provider,
            method=method_upper,
            endpoint=endpoint,
            full_url=actual_url,
            params=params,
            json_body=json_body,
            headers=headers,
            status_code=status_code,
            elapsed_ms=elapsed_ms,
            logged_json=parsed_json,
            error=_build_http_error_message(provider, status_code, parsed_json),
            secrets=secrets,
        )

    if json_error is not None:
        return _log_and_return(
            ok=False,
            data=None,
            provider=provider,
            method=method_upper,
            endpoint=endpoint,
            full_url=actual_url,
            params=params,
            json_body=json_body,
            headers=headers,
            status_code=status_code,
            elapsed_ms=elapsed_ms,
            logged_json=None,
            error=json_error,
            secrets=secrets,
        )

    return _log_and_return(
        ok=True,
        data=parsed_json,
        provider=provider,
        method=method_upper,
        endpoint=endpoint,
        full_url=actual_url,
        params=params,
        json_body=json_body,
        headers=headers,
        status_code=status_code,
        elapsed_ms=elapsed_ms,
        logged_json=parsed_json,
        error=None,
        secrets=secrets,
    )
