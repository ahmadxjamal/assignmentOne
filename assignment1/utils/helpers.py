"""Formatting and weather mapping helpers for DayTrip."""

from __future__ import annotations

WMO_WEATHER_DESCRIPTIONS: dict[int, tuple[str, str]] = {
    0: ("☀️", "Clear sky"),
    1: ("🌤️", "Mainly clear"),
    2: ("⛅", "Partly cloudy"),
    3: ("☁️", "Overcast"),
    45: ("🌫️", "Fog"),
    48: ("🌫️", "Depositing rime fog"),
    51: ("🌦️", "Light drizzle"),
    53: ("🌦️", "Moderate drizzle"),
    55: ("🌧️", "Dense drizzle"),
    56: ("🌧️", "Light freezing drizzle"),
    57: ("🌧️", "Dense freezing drizzle"),
    61: ("🌧️", "Slight rain"),
    63: ("🌧️", "Moderate rain"),
    65: ("🌧️", "Heavy rain"),
    66: ("🌧️", "Light freezing rain"),
    67: ("🌧️", "Heavy freezing rain"),
    71: ("🌨️", "Slight snow fall"),
    73: ("🌨️", "Moderate snow fall"),
    75: ("❄️", "Heavy snow fall"),
    77: ("❄️", "Snow grains"),
    80: ("🌦️", "Slight rain showers"),
    81: ("🌧️", "Moderate rain showers"),
    82: ("⛈️", "Violent rain showers"),
    85: ("🌨️", "Slight snow showers"),
    86: ("❄️", "Heavy snow showers"),
    95: ("⛈️", "Thunderstorm"),
    96: ("⛈️", "Thunderstorm with slight hail"),
    99: ("⛈️", "Thunderstorm with heavy hail"),
}

INDOOR_WEATHER_CODES = {
    51, 53, 55, 56, 57,
    61, 63, 65, 66, 67,
    71, 73, 75, 77,
    80, 81, 82, 85, 86,
    95, 96, 99,
}


def describe_weather_code(code: int | None) -> tuple[str, str]:
    """Return an (icon, description) pair for a WMO weather code."""
    if code is None:
        return ("🌡️", "Unknown")
    return WMO_WEATHER_DESCRIPTIONS.get(int(code), ("🌡️", f"Weather code {code}"))


def format_distance(meters: float | int | None) -> str:
    """Format a distance in meters into a readable string (m or km)."""
    if meters is None:
        return "N/A"
    value = float(meters)
    if value < 1000:
        return f"{round(value)} m"
    return f"{value / 1000:.2f} km"


def format_duration(seconds: float | int | None) -> str:
    """Format a duration in seconds into minutes and hours."""
    if seconds is None:
        return "N/A"
    total_seconds = max(0, int(round(float(seconds))))
    minutes, sec = divmod(total_seconds, 60)
    hours, minutes = divmod(minutes, 60)
    if hours > 0:
        return f"{hours} hr {minutes} min"
    if minutes > 0:
        return f"{minutes} min"
    return f"{sec} sec"
