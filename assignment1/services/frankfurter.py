"""Frankfurter v2 API integration for currency reference rates."""

from __future__ import annotations

from typing import Any

from config.settings import FRANKFURTER_CURRENCIES_URL, FRANKFURTER_RATES_URL
from services.api_client import ApiResult, make_request

PROVIDER_NAME = "Frankfurter"


def get_currencies(requester: Any = None) -> ApiResult:
    """Retrieve the supported currency directory from Frankfurter v2."""
    result = make_request(
        PROVIDER_NAME,
        "GET",
        FRANKFURTER_CURRENCIES_URL,
        requester=requester,
    )
    if not result.ok:
        return result

    payload = result.data
    currencies: list[dict[str, str]] = []

    if isinstance(payload, list):
        for item in payload:
            if not isinstance(item, dict):
                continue
            code = str(item.get("iso_code") or "").strip().upper()
            name = str(item.get("name") or "").strip()
            symbol = str(item.get("symbol") or "").strip()
            if code:
                currencies.append({"iso_code": code, "name": name or code, "symbol": symbol})
    elif isinstance(payload, dict):
        for code, name in payload.items():
            cleaned = str(code).strip().upper()
            if cleaned:
                currencies.append({"iso_code": cleaned, "name": str(name), "symbol": ""})
    else:
        return ApiResult(
            ok=False,
            data=None,
            status_code=result.status_code,
            error="Unexpected currency list format from Frankfurter.",
            response_time_ms=result.response_time_ms,
        )

    currencies.sort(key=lambda c: c["iso_code"])
    return ApiResult(
        ok=True,
        data=currencies,
        status_code=result.status_code,
        response_time_ms=result.response_time_ms,
    )


def convert_currency(
    base_currency: str,
    target_currency: str,
    amount: float,
    requester: Any = None,
) -> ApiResult:
    """Fetch a reference exchange rate and compute the converted amount."""
    base = base_currency.strip().upper()
    target = target_currency.strip().upper()

    if not base or not target:
        return ApiResult(ok=False, data=None, error="Both base and target currencies are required.")
    if amount < 0:
        return ApiResult(ok=False, data=None, error="Amount must be zero or greater.")

    result = make_request(
        PROVIDER_NAME,
        "GET",
        FRANKFURTER_RATES_URL,
        params={"base": base, "quotes": target},
        requester=requester,
    )
    if not result.ok:
        return result

    payload = result.data
    if not isinstance(payload, list):
        return ApiResult(
            ok=False,
            data=None,
            status_code=result.status_code,
            error="Unexpected exchange rate response format from Frankfurter.",
            response_time_ms=result.response_time_ms,
        )

    matched_row: dict[str, Any] | None = None
    for row in payload:
        if isinstance(row, dict) and str(row.get("quote", "")).strip().upper() == target:
            matched_row = row
            break

    if matched_row is None or matched_row.get("rate") is None:
        return ApiResult(
            ok=False,
            data=None,
            status_code=result.status_code,
            error=f"No reference exchange rate available for {base} to {target}.",
            response_time_ms=result.response_time_ms,
        )

    rate = float(matched_row["rate"])
    converted = round(float(amount) * rate, 4)

    return ApiResult(
        ok=True,
        data={
            "base": base,
            "target": target,
            "amount": float(amount),
            "rate": rate,
            "converted_amount": converted,
            "date": str(matched_row.get("date") or "Unknown"),
        },
        status_code=result.status_code,
        response_time_ms=result.response_time_ms,
    )
