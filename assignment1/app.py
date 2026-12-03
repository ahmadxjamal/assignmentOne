"""DayTrip – Smart City Explorer: Streamlit web application."""

from __future__ import annotations

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from config.settings import (
    get_ors_api_key,
    is_ors_key_configured,
    mask_api_key,
    save_ors_api_key,
)
from services.api_client import ApiResult
from services.frankfurter import convert_currency, get_currencies
from services.open_meteo import geocode_city, get_weather_forecast
from services.openrouteservice import (
    ORS_PROFILES,
    POI_CATEGORY_GROUPS,
    check_connection,
    geocode_place,
    get_directions,
    search_pois,
)
from utils.api_logger import clear_api_logs, get_api_logs
from utils.helpers import format_distance, format_duration

PAGES = [
    "Home",
    "City Explorer",
    "Weather",
    "Route Planner",
    "Currency Converter",
    "API Inspector",
    "API Settings",
]


def _apply_styles() -> None:
    """Apply clean, student-friendly navy and slate styling."""
    st.markdown(
        """
        <style>
        .main .block-container {
            padding-top: 2rem;
            padding-bottom: 2.5rem;
            max-width: 1120px;
        }
        h1, h2, h3 {
            color: #1E3A5F;
        }
        .dt-card {
            background-color: #FFFFFF;
            border: 1px solid #E2E8F0;
            border-radius: 8px;
            padding: 1rem 1.25rem;
            margin-bottom: 1rem;
        }
        .dt-card-title {
            color: #1E3A5F;
            font-weight: 600;
            font-size: 1.05rem;
            margin-bottom: 0.35rem;
        }
        .dt-muted {
            color: #475569;
            font-size: 0.92rem;
        }
        .dt-badge-ok {
            display: inline-block;
            background-color: #DCFCE7;
            color: #166534;
            padding: 0.2rem 0.6rem;
            border-radius: 999px;
            font-size: 0.85rem;
            font-weight: 600;
        }
        .dt-badge-warn {
            display: inline-block;
            background-color: #FEF3C7;
            color: #92400E;
            padding: 0.2rem 0.6rem;
            border-radius: 999px;
            font-size: 0.85rem;
            font-weight: 600;
        }
        </style>
        """,
        unsafe_allow_html=True,
    )


def _init_session_state() -> None:
    """Initialize required Streamlit session state keys once."""
    defaults = {
        "api_logs": [],
        "city_search_results": [],
        "selected_city": None,
        "city_pois": [],
        "weather_city_results": [],
        "weather_selected_city": None,
        "weather_forecast": None,
        "route_start_matches": [],
        "route_end_matches": [],
        "route_result": None,
        "route_summary_meta": None,
        "currency_result": None,
    }
    for key, value in defaults.items():
        if key not in st.session_state:
            st.session_state[key] = value


@st.cache_data(ttl=600, show_spinner=False)
def _cached_weather_forecast(latitude: float, longitude: float) -> ApiResult:
    """Cache weather forecast responses briefly to avoid repeated requests on reruns."""
    return get_weather_forecast(latitude, longitude)


@st.cache_data(ttl=3600, show_spinner=False)
def _cached_currencies() -> ApiResult:
    """Cache supported Frankfurter currencies for 1 hour."""
    return get_currencies()


def _load_weather_into_state(latitude: float, longitude: float) -> None:
    """Fetch weather forecast and update session state, avoiding caching errors."""
    with st.spinner("Fetching weather forecast from Open-Meteo..."):
        w_res = _cached_weather_forecast(latitude, longitude)
    if w_res.ok:
        st.session_state["weather_forecast"] = w_res.data
    else:
        _cached_weather_forecast.clear()
        st.error(w_res.error)


def _render_sidebar() -> str:
    """Render sidebar navigation and live status summary."""
    with st.sidebar:
        st.markdown("## 🧭 DayTrip")
        st.caption("Smart City Explorer")
        st.divider()

        page = st.radio("Navigation", PAGES, label_visibility="collapsed")

        st.divider()
        key = get_ors_api_key()
        if is_ors_key_configured(key):
            st.markdown(
                f"<span class='dt-badge-ok'>ORS Key: Configured</span><br>"
                f"<span class='dt-muted'>Key: {mask_api_key(key)}</span>",
                unsafe_allow_html=True,
            )
        else:
            st.markdown(
                "<span class='dt-badge-warn'>ORS Key: Not Configured</span><br>"
                "<span class='dt-muted'>Open API Settings to add your key.</span>",
                unsafe_allow_html=True,
            )

        logs = get_api_logs()
        st.caption(f"Recorded API requests: {len(logs)}")
    return page


def render_home_page() -> None:
    """Render the Home overview page."""
    st.title("DayTrip – Smart City Explorer")
    st.markdown(
        "A lightweight **Web Services Technologies** project demonstrating real-time "
        "consumption of multiple RESTful APIs, JSON parsing, API key configuration, "
        "and live HTTP request inspection."
    )

    key = get_ors_api_key()
    if is_ors_key_configured(key):
        st.success(f"openrouteservice API key is configured ({mask_api_key(key)}).")
    else:
        st.warning(
            "openrouteservice API key is not configured yet. "
            "City Explorer and Route Planner require a free HeiGIT API key — configure it on the **API Settings** page. "
            "Weather and Currency Converter work without an API key."
        )

    st.subheader("Approved REST API Providers")
    col1, col2, col3 = st.columns(3)

    with col1:
        st.markdown(
            """
            <div class="dt-card">
                <div class="dt-card-title">🌦️ Open-Meteo</div>
                <p class="dt-muted"><strong>Role:</strong> City geocoding & weather forecasts</p>
                <p class="dt-muted"><strong>Auth:</strong> No API key required</p>
                <p class="dt-muted"><strong>Endpoints:</strong><br>
                <code>GET /v1/search</code><br>
                <code>GET /v1/forecast</code></p>
            </div>
            """,
            unsafe_allow_html=True,
        )

    with col2:
        st.markdown(
            """
            <div class="dt-card">
                <div class="dt-card-title">🗺️ openrouteservice (HeiGIT)</div>
                <p class="dt-muted"><strong>Role:</strong> Geocoding, nearby POIs & routing</p>
                <p class="dt-muted"><strong>Auth:</strong> <code>Authorization</code> HTTP header</p>
                <p class="dt-muted"><strong>Host:</strong> <code>api.heigit.org</code></p>
            </div>
            """,
            unsafe_allow_html=True,
        )

    with col3:
        st.markdown(
            """
            <div class="dt-card">
                <div class="dt-card-title">💱 Frankfurter v2</div>
                <p class="dt-muted"><strong>Role:</strong> Reference currency exchange rates</p>
                <p class="dt-muted"><strong>Auth:</strong> No API key required</p>
                <p class="dt-muted"><strong>Endpoints:</strong><br>
                <code>GET /v2/currencies</code><br>
                <code>GET /v2/rates</code></p>
            </div>
            """,
            unsafe_allow_html=True,
        )

    st.subheader("How to Use This Application")
    st.markdown(
        """
        1. **API Settings** – Enter and test your free openrouteservice key from HeiGIT (saved locally in `.env`).
        2. **City Explorer** – Search for a city and browse nearby attractions and points of interest.
        3. **Weather** – View current weather, a 5-day forecast, and rule-based activity suggestions.
        4. **Route Planner** – Calculate distance and travel duration between two locations.
        5. **Currency Converter** – Convert between currencies using live Frankfurter reference rates.
        6. **API Inspector** – Inspect every outgoing REST request, status code, response time, and JSON payload.
        """
    )

