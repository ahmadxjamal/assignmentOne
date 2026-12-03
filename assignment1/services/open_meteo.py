"""Open-Meteo API integration for city geocoding and weather forecasts."""

from __future__ import annotations

from typing import Any

from config.settings import OPEN_METEO_FORECAST_URL, OPEN_METEO_GEOCODING_URL
from services.api_client import ApiResult, make_request
from utils.helpers import INDOOR_WEATHER_CODES, describe_weather_code

PROVIDER_NAME = "Open-Meteo"


def get_activity_suggestion(weather_code: int | None, temperature_c: float | None = None) -> dict[str, str]:
    """Return a rule-based activity suggestion derived from actual weather data."""
    if weather_code is not None and int(weather_code) in INDOOR_WEATHER_CODES:
        return {
            "category": "indoor",
            "message": "Consider indoor activities.",
            "reason": "Current weather conditions indicate precipitation or storms.",
        }

    _, condition = describe_weather_code(weather_code)
    temp_note = f" ({temperature_c:.1f} °C)" if temperature_c is not None else ""
    return {
        "category": "outdoor",
        "message": "Good conditions for outdoor activities.",
        "reason": f"Conditions are {condition.lower()}{temp_note} with no precipitation.",
    }


def geocode_city(city_name: str, count: int = 5, requester: Any = None) -> ApiResult:
    """Search for matching cities and their coordinates using Open-Meteo Geocoding."""
    cleaned = city_name.strip()
    if not cleaned:
        return ApiResult(ok=False, data=None, error="Please enter a city name.")

    result = make_request(
        PROVIDER_NAME,
        "GET",
        OPEN_METEO_GEOCODING_URL,
        params={"name": cleaned, "count": count, "language": "en", "format": "json"},
        requester=requester,
    )
    if not result.ok:
        return result

    if not isinstance(result.data, dict):
        return ApiResult(
            ok=False,
            data=None,
            status_code=result.status_code,
            error="Unexpected geocoding response structure from Open-Meteo.",
            response_time_ms=result.response_time_ms,
        )

    raw_results = result.data.get("results") or []
    if not isinstance(raw_results, list):
        raw_results = []

    cities: list[dict[str, Any]] = []
    for item in raw_results:
        if not isinstance(item, dict):
            continue
        lat = item.get("latitude")
        lon = item.get("longitude")
        name = item.get("name")
        if lat is None or lon is None or not name:
            continue
        parts = [name, item.get("admin1"), item.get("country")]
        label = ", ".join(str(p) for p in parts if p)
        cities.append(
            {
                "name": name,
                "country": item.get("country", ""),
                "admin1": item.get("admin1", ""),
                "latitude": float(lat),
                "longitude": float(lon),
                "timezone": item.get("timezone", ""),
                "population": item.get("population"),
                "label": label,
            }
        )

    return ApiResult(
        ok=True,
        data=cities,
        status_code=result.status_code,
        response_time_ms=result.response_time_ms,
    )


def get_weather_forecast(
    latitude: float,
    longitude: float,
    forecast_days: int = 5,
    requester: Any = None,
) -> ApiResult:
    """Retrieve current weather and upcoming daily forecast from Open-Meteo."""
    params = {
        "latitude": float(latitude),
        "longitude": float(longitude),
        "current": "temperature_2m,relative_humidity_2m,weather_code,wind_speed_10m",
        "daily": "weather_code,temperature_2m_max,temperature_2m_min,precipitation_sum",
        "timezone": "auto",
        "forecast_days": int(forecast_days),
    }
    result = make_request(
        PROVIDER_NAME,
        "GET",
        OPEN_METEO_FORECAST_URL,
        params=params,
        requester=requester,
    )
    if not result.ok:
        return result

    payload = result.data
    if not isinstance(payload, dict) or not isinstance(payload.get("current"), dict):
        return ApiResult(
            ok=False,
            data=None,
            status_code=result.status_code,
            error="Open-Meteo response did not include expected weather fields.",
            response_time_ms=result.response_time_ms,
        )

    current_raw = payload["current"]
    current_code = current_raw.get("weather_code")
    current_temp = current_raw.get("temperature_2m")
    icon, condition = describe_weather_code(current_code)

    daily_raw = payload.get("daily") if isinstance(payload.get("daily"), dict) else {}
    dates = daily_raw.get("time") or []
    codes = daily_raw.get("weather_code") or []
    max_temps = daily_raw.get("temperature_2m_max") or []
    min_temps = daily_raw.get("temperature_2m_min") or []
    precips = daily_raw.get("precipitation_sum") or []

    daily_forecast: list[dict[str, Any]] = []
    for idx, date_str in enumerate(dates):
        day_code = codes[idx] if idx < len(codes) else None
        day_icon, day_condition = describe_weather_code(day_code)
        daily_forecast.append(
            {
                "date": date_str,
                "weather_code": day_code,
                "icon": day_icon,
                "condition": day_condition,
                "temp_max": max_temps[idx] if idx < len(max_temps) else None,
                "temp_min": min_temps[idx] if idx < len(min_temps) else None,
                "precipitation_sum": precips[idx] if idx < len(precips) else None,
            }
        )

    structured = {
        "latitude": payload.get("latitude", latitude),
        "longitude": payload.get("longitude", longitude),
        "timezone": payload.get("timezone", "auto"),
        "current": {
            "time": current_raw.get("time", ""),
            "temperature": current_temp,
            "humidity": current_raw.get("relative_humidity_2m"),
            "wind_speed": current_raw.get("wind_speed_10m"),
            "weather_code": current_code,
            "icon": icon,
            "condition": condition,
        },
        "daily": daily_forecast,
        "suggestion": get_activity_suggestion(current_code, current_temp),
    }

    return ApiResult(
        ok=True,
        data=structured,
        status_code=result.status_code,
        response_time_ms=result.response_time_ms,
    )
