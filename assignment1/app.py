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

def render_city_explorer_page() -> None:
    """Render Feature 1: City Explorer using openrouteservice Geocoding & POI APIs."""
    st.title("🏙️ City Explorer")
    st.caption("Search for a city with openrouteservice Pelias Geocoding and explore nearby attractions.")

    if not is_ors_key_configured():
        st.warning("Please configure your openrouteservice API key in **API Settings** to use City Explorer.")

    with st.form("city_search_form"):
        city_query = st.text_input("City Name", placeholder="e.g., Heidelberg, Berlin, Lisbon")
        submitted = st.form_submit_button("Search City")

    if submitted:
        with st.spinner("Searching city coordinates..."):
            result = geocode_place(city_query, size=5)
        if not result.ok:
            st.error(result.error)
        elif not result.data:
            st.info("No matching cities were found. Try another search term.")
            st.session_state["city_search_results"] = []
        else:
            st.session_state["city_search_results"] = result.data
            st.session_state["selected_city"] = result.data[0]
            st.session_state["city_pois"] = []

    matches = st.session_state.get("city_search_results") or []
    if matches:
        labels = [m["label"] for m in matches]
        current_selected = st.session_state.get("selected_city")
        default_idx = 0
        if current_selected and current_selected.get("label") in labels:
            default_idx = labels.index(current_selected["label"])

        chosen_label = st.selectbox("Matching Locations", labels, index=default_idx)
        chosen_city = matches[labels.index(chosen_label)]
        if current_selected != chosen_city:
            st.session_state["selected_city"] = chosen_city
            st.session_state["city_pois"] = []

    selected = st.session_state.get("selected_city")
    if not selected:
        return

    st.subheader("Selected City Information")
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("City / Place", selected.get("name") or "-")
    c2.metric("Country", selected.get("country") or "-")
    c3.metric("Latitude", f"{selected['latitude']:.4f}")
    c4.metric("Longitude", f"{selected['longitude']:.4f}")
    st.caption(f"Full location label: {selected.get('label', '-')}")

    st.subheader("Nearby Attractions & Points of Interest")
    col_a, col_b = st.columns([2, 1])
    with col_a:
        selected_group_ids = st.multiselect(
            "POI Categories",
            options=list(POI_CATEGORY_GROUPS.keys()),
            default=[620, 220, 130],
            format_func=lambda gid: POI_CATEGORY_GROUPS[gid],
        )
    with col_b:
        radius = st.select_slider("Search Radius (meters)", options=[500, 1000, 1500, 2000], value=1500)

    if st.button("Find Nearby Attractions"):
        with st.spinner("Fetching nearby points of interest..."):
            poi_res = search_pois(
                selected["longitude"],
                selected["latitude"],
                buffer_meters=radius,
                category_group_ids=selected_group_ids or None,
                limit=20,
            )
        if not poi_res.ok:
            st.error(poi_res.error)
        else:
            st.session_state["city_pois"] = poi_res.data or []
            if not st.session_state["city_pois"]:
                st.info("No points of interest found within the selected radius and categories.")

    pois = st.session_state.get("city_pois") or []
    if pois:
        st.write(f"Found **{len(pois)}** places near **{selected['name']}**:")
        rows = [
            {
                "Place Name": p["name"],
                "Category": p["category"],
                "Address": p["address"] or "-",
                "Opening Hours": p["opening_hours"] or "-",
                "Latitude": round(p["latitude"], 5),
                "Longitude": round(p["longitude"], 5),
            }
            for p in pois
        ]
        st.dataframe(pd.DataFrame(rows), hide_index=True, width="stretch")

        if st.checkbox("Show simple coordinate map"):
            map_df = pd.DataFrame([{"lat": p["latitude"], "lon": p["longitude"]} for p in pois])
            st.map(map_df)


def render_route_planner_page() -> None:
    """Render Feature 3: Route Planner using openrouteservice Geocoding & Directions."""
    st.title("🛣️ Route Planner")
    st.caption("Calculate distance and travel duration between two locations using openrouteservice.")

    if not is_ors_key_configured():
        st.warning("Please configure your openrouteservice API key in **API Settings** to plan routes.")

    with st.form("route_lookup_form"):
        col1, col2 = st.columns(2)
        with col1:
            start_query = st.text_input("Start Location", placeholder="e.g., Heidelberg Hauptbahnhof")
        with col2:
            end_query = st.text_input("Destination Location", placeholder="e.g., Heidelberg Castle")

        profile = st.selectbox(
            "Transport Profile",
            options=list(ORS_PROFILES.keys()),
            format_func=lambda p: ORS_PROFILES[p],
        )
        find_btn = st.form_submit_button("Calculate Route")

    if find_btn:
        if not start_query.strip() or not end_query.strip():
            st.error("Please enter both a start location and a destination.")
        else:
            with st.spinner("Resolving start and destination coordinates..."):
                start_res = geocode_place(start_query, size=3)
                end_res = geocode_place(end_query, size=3)

            if not start_res.ok:
                st.error(f"Start location error: {start_res.error}")
            elif not end_res.ok:
                st.error(f"Destination error: {end_res.error}")
            elif not start_res.data:
                st.info(f"No matches found for start location '{start_query}'.")
            elif not end_res.data:
                st.info(f"No matches found for destination '{end_query}'.")
            else:
                st.session_state["route_start_matches"] = start_res.data
                st.session_state["route_end_matches"] = end_res.data
                start_loc = start_res.data[0]
                end_loc = end_res.data[0]

                with st.spinner("Calculating route..."):
                    dir_res = get_directions(
                        start_loc["longitude"],
                        start_loc["latitude"],
                        end_loc["longitude"],
                        end_loc["latitude"],
                        profile=profile,
                    )
                if not dir_res.ok:
                    st.error(dir_res.error)
                else:
                    st.session_state["route_result"] = dir_res.data
                    st.session_state["route_summary_meta"] = {
                        "start_label": start_loc["label"],
                        "end_label": end_loc["label"],
                    }

    start_matches = st.session_state.get("route_start_matches") or []
    end_matches = st.session_state.get("route_end_matches") or []
    if len(start_matches) > 1 or len(end_matches) > 1:
        with st.expander("Refine Matched Locations (optional)"):
            s_idx = 0
            e_idx = 0
            if start_matches:
                s_labels = [m["label"] for m in start_matches]
                s_pick = st.selectbox("Start Match", s_labels)
                s_idx = s_labels.index(s_pick)
            if end_matches:
                e_labels = [m["label"] for m in end_matches]
                e_pick = st.selectbox("Destination Match", e_labels)
                e_idx = e_labels.index(e_pick)
            refine_profile = st.selectbox(
                "Profile",
                options=list(ORS_PROFILES.keys()),
                format_func=lambda p: ORS_PROFILES[p],
                key="refine_profile_select",
            )
            if st.button("Recalculate with Selected Matches"):
                s_loc = start_matches[s_idx]
                e_loc = end_matches[e_idx]
                dir_res = get_directions(
                    s_loc["longitude"],
                    s_loc["latitude"],
                    e_loc["longitude"],
                    e_loc["latitude"],
                    profile=refine_profile,
                )
                if dir_res.ok:
                    st.session_state["route_result"] = dir_res.data
                    st.session_state["route_summary_meta"] = {
                        "start_label": s_loc["label"],
                        "end_label": e_loc["label"],
                    }
                else:
                    st.error(dir_res.error)

    route = st.session_state.get("route_result")
    meta = st.session_state.get("route_summary_meta")
    if not route or not meta:
        return

    st.subheader("Route Summary")
    st.markdown(f"**From:** {meta['start_label']}  \n**To:** {meta['end_label']}")
    r1, r2, r3 = st.columns(3)
    r1.metric("Transport Mode", route["profile_label"])
    r2.metric("Distance", format_distance(route.get("distance_m")))
    r3.metric("Estimated Duration", format_duration(route.get("duration_s")))

    steps = route.get("steps") or []
    if steps:
        with st.expander(f"Route Steps ({len(steps)} instructions)"):
            step_rows = [
                {
                    "Step": idx + 1,
                    "Instruction": s["instruction"],
                    "Road / Street": s["name"] or "-",
                    "Distance": format_distance(s.get("distance_m")),
                    "Duration": format_duration(s.get("duration_s")),
                }
                for idx, s in enumerate(steps)
            ]
            st.dataframe(pd.DataFrame(step_rows), hide_index=True, width="stretch")

def render_api_inspector_page() -> None:
    """Render the API Inspector page showing all live outgoing REST requests."""
    st.title("🔍 API Inspector")
    st.caption(
        "Live log of outgoing HTTP requests made by DayTrip. "
        "Sensitive headers and credentials are automatically redacted."
    )

    logs = get_api_logs()

    col_btn, col_filter_p, col_filter_s = st.columns([1, 1.5, 1.5])
    with col_btn:
        if st.button("Clear Request History"):
            clear_api_logs()
            st.rerun()

    providers = ["All"] + sorted({entry["provider"] for entry in logs})
    with col_filter_p:
        selected_provider = st.selectbox("Filter by API Provider", providers)
    with col_filter_s:
        selected_status = st.selectbox("Filter by Status", ["All", "Success (2xx)", "Failed / Error"])

    filtered_logs = logs
    if selected_provider != "All":
        filtered_logs = [e for e in filtered_logs if e["provider"] == selected_provider]
    if selected_status == "Success (2xx)":
        filtered_logs = [e for e in filtered_logs if e["status_code"] is not None and 200 <= e["status_code"] < 300]
    elif selected_status == "Failed / Error":
        filtered_logs = [
            e for e in filtered_logs if e["status_code"] is None or e["status_code"] >= 400 or e["error_message"]
        ]

    total_count = len(logs)
    success_count = sum(1 for e in logs if e["status_code"] is not None and 200 <= e["status_code"] < 300)
    failed_count = total_count - success_count
    avg_ms = round(sum(e["response_time_ms"] for e in logs) / total_count, 1) if total_count else 0.0

    m1, m2, m3, m4 = st.columns(4)
    m1.metric("Total Requests", total_count)
    m2.metric("Successful (2xx)", success_count)
    m3.metric("Failed / Errors", failed_count)
    m4.metric("Avg Response Time", f"{avg_ms} ms")

    if not filtered_logs:
        st.info("No API requests recorded yet. Use any feature page or Test Connection to generate real API traffic.")
        return

    table_rows = [
        {
            "ID": entry["id"],
            "API Provider": entry["provider"],
            "HTTP Method": entry["method"],
            "Endpoint": entry["endpoint"],
            "Status Code": entry["status_code"] if entry["status_code"] is not None else "Error",
            "Response Time": f"{entry['response_time_ms']} ms",
            "Request Time": entry["request_time"],
        }
        for entry in filtered_logs
    ]
    st.subheader("Request History")
    st.dataframe(pd.DataFrame(table_rows), hide_index=True, width="stretch")

    st.subheader("Request & Response Details")
    options = {
        entry["id"]: (
            f"#{entry['id']} | {entry['provider']} | {entry['method']} {entry['endpoint']} "
            f"| Status: {entry['status_code'] if entry['status_code'] is not None else 'Error'} "
            f"| {entry['request_time']}"
        )
        for entry in filtered_logs
    }
    selected_id = st.selectbox("Select a Request to Inspect", list(options.keys()), format_func=lambda i: options[i])
    selected_entry = next(e for e in filtered_logs if e["id"] == selected_id)

    d1, d2, d3 = st.columns(3)
    d1.metric("HTTP Method", selected_entry["method"])
    d2.metric(
        "Response Status Code",
        str(selected_entry["status_code"]) if selected_entry["status_code"] is not None else "Connection / Timeout Error",
    )
    d3.metric("Response Time", f"{selected_entry['response_time_ms']} ms")

    st.markdown("**Full Request URL**")
    st.code(selected_entry["full_url"], language="text")

    if selected_entry["error_message"]:
        st.error(f"**Error Message:** {selected_entry['error_message']}")

    col_left, col_right = st.columns(2)
    with col_left:
        st.markdown("**Query Parameters**")
        if selected_entry["query_params"]:
            st.json(selected_entry["query_params"])
        else:
            st.caption("None")

        st.markdown("**Request Headers (Sanitized)**")
        if selected_entry["request_headers"]:
            st.json(selected_entry["request_headers"])
        else:
            st.caption("None")

    with col_right:
        st.markdown("**Request Body**")
        if selected_entry["request_body"] is not None:
            st.json(selected_entry["request_body"])
        else:
            st.caption("None")

    st.markdown("**Response JSON**")
    if selected_entry["response_json"] is not None:
        st.json(selected_entry["response_json"])
    else:
        st.caption("No JSON response body recorded.")


def render_api_settings_page() -> None:
    """Render the API Settings page for configuring and testing the openrouteservice key."""
    st.title("⚙️ API Settings")
    st.caption("Configure your personal openrouteservice (HeiGIT) API key without editing source code.")

    current_key = get_ors_api_key()
    if is_ors_key_configured(current_key):
        st.success(f"Current Status: Configured ({mask_api_key(current_key)})")
    else:
        st.warning("Current Status: Not configured. Enter your openrouteservice API key below.")

    with st.expander("How to obtain a free openrouteservice API key from HeiGIT", expanded=not is_ors_key_configured(current_key)):
        st.markdown(
            """
            1. Visit **[https://account.heigit.org/](https://account.heigit.org/)** and sign up for a free account.
            2. Create or copy your personal **openrouteservice** API token from your HeiGIT dashboard.
            3. Paste the token in the field below and click **Save Key** (saved locally in `.env`, which is ignored by Git).
            4. Click **Test Connection** to verify the key against `https://api.heigit.org/pelias/v1/search`.

            *Note: Open-Meteo and Frankfurter do not require API keys.*
            """
        )

    new_key = st.text_input(
        "openrouteservice API Key",
        value="",
        type="password",
        placeholder="Paste your HeiGIT API key here to save or update",
        help="Your full API key is never displayed or logged in the API Inspector.",
    )

    col_save, col_test = st.columns(2)
    with col_save:
        if st.button("Save Key"):
            cleaned = new_key.strip()
            if not is_ors_key_configured(cleaned):
                st.error("Please enter a valid non-empty openrouteservice API key before saving.")
            else:
                save_ors_api_key(cleaned)
                st.success(f"API key saved to `.env` ({mask_api_key(cleaned)}).")

    with col_test:
        if st.button("Test Connection"):
            candidate = new_key.strip() or get_ors_api_key()
            if not is_ors_key_configured(candidate):
                st.error("Connection test failed: No openrouteservice API key is configured.")
            else:
                with st.spinner("Testing connection to https://api.heigit.org ..."):
                    res = check_connection(api_key=candidate)
                if res.ok:
                    st.success(
                        f"Connection successful! Received HTTP {res.status_code} "
                        f"in {res.response_time_ms} ms."
                    )
                else:
                    st.error(f"Connection test failed: {res.error}")
def render_weather_page() -> None:
    """Render Feature 2: Weather forecast using Open-Meteo."""
    st.title("🌦️ Weather Forecast")
    st.caption("Retrieve real-time conditions and a 5-day forecast from Open-Meteo (no API key required).")

    explorer_city = st.session_state.get("selected_city")
    if explorer_city:
        if st.button(f"Load Weather for Selected City ({explorer_city['name']})"):
            st.session_state["weather_selected_city"] = {
                "name": explorer_city["name"],
                "label": explorer_city["label"],
                "latitude": explorer_city["latitude"],
                "longitude": explorer_city["longitude"],
            }
            _load_weather_into_state(explorer_city["latitude"], explorer_city["longitude"])

    with st.form("weather_search_form"):
        city_input = st.text_input("Or Search Any City", placeholder="e.g., Berlin, Vienna, Tokyo")
        search_btn = st.form_submit_button("Get Weather")

    if search_btn:
        with st.spinner("Geocoding city via Open-Meteo..."):
            geo_res = geocode_city(city_input, count=5)
        if not geo_res.ok:
            st.error(geo_res.error)
        elif not geo_res.data:
            st.info("No matching city found on Open-Meteo.")
            st.session_state["weather_city_results"] = []
        else:
            st.session_state["weather_city_results"] = geo_res.data
            first = geo_res.data[0]
            st.session_state["weather_selected_city"] = first
            _load_weather_into_state(first["latitude"], first["longitude"])

    weather_matches = st.session_state.get("weather_city_results") or []
    if len(weather_matches) > 1:
        labels = [c["label"] for c in weather_matches]
        current_w_city = st.session_state.get("weather_selected_city")
        idx = labels.index(current_w_city["label"]) if current_w_city and current_w_city.get("label") in labels else 0
        picked_label = st.selectbox("Select City Match", labels, index=idx)
        picked_city = weather_matches[labels.index(picked_label)]
        if current_w_city != picked_city:
            st.session_state["weather_selected_city"] = picked_city
            _load_weather_into_state(picked_city["latitude"], picked_city["longitude"])

    forecast = st.session_state.get("weather_forecast")
    w_city = st.session_state.get("weather_selected_city")
    if not forecast or not w_city:
        return

    current = forecast["current"]
    suggestion = forecast["suggestion"]

    st.subheader(f"Current Weather in {w_city.get('label', w_city.get('name', 'City'))}")
    m1, m2, m3, m4 = st.columns(4)
    temp_val = f"{current['temperature']} °C" if current.get("temperature") is not None else "N/A"
    hum_val = f"{current['humidity']} %" if current.get("humidity") is not None else "N/A"
    wind_val = f"{current['wind_speed']} km/h" if current.get("wind_speed") is not None else "N/A"

    m1.metric("Temperature", temp_val)
    m2.metric("Condition", f"{current['icon']} {current['condition']}")
    m3.metric("Humidity", hum_val)
    m4.metric("Wind Speed", wind_val)
    st.caption(f"Observation time: {current.get('time', '-') } ({forecast.get('timezone', 'auto')})")

    if suggestion["category"] == "outdoor":
        st.success(f"**Activity Suggestion:** {suggestion['message']} — {suggestion['reason']}")
    else:
        st.info(f"**Activity Suggestion:** {suggestion['message']} — {suggestion['reason']}")

    daily = forecast.get("daily") or []
    if daily:
        st.subheader("Upcoming Days Forecast")
        table_rows = [
            {
                "Date": day["date"],
                "Condition": f"{day['icon']} {day['condition']}",
                "Min Temp (°C)": day["temp_min"],
                "Max Temp (°C)": day["temp_max"],
                "Precipitation (mm)": day["precipitation_sum"],
            }
            for day in daily
        ]
        st.dataframe(pd.DataFrame(table_rows), hide_index=True, width="stretch")

        fig = go.Figure()
        fig.add_trace(
            go.Scatter(
                x=[d["date"] for d in daily],
                y=[d["temp_max"] for d in daily],
                mode="lines+markers",
                name="Max Temp (°C)",
                line=dict(color="#1E3A5F", width=2),
            )
        )
        fig.add_trace(
            go.Scatter(
                x=[d["date"] for d in daily],
                y=[d["temp_min"] for d in daily],
                mode="lines+markers",
                name="Min Temp (°C)",
                line=dict(color="#2563EB", width=2, dash="dot"),
            )
        )
        fig.update_layout(
            title="Daily Temperature Forecast (°C)",
            xaxis_title="Date",
            yaxis_title="Temperature (°C)",
            height=320,
            margin=dict(l=20, r=20, t=45, b=20),
        )
        st.plotly_chart(fig, width="stretch")

def render_currency_converter_page() -> None:
    """Render Feature 4: Currency Converter using Frankfurter v2."""
    st.title("💱 Currency Converter")
    st.caption("Convert amounts using live reference exchange rates from Frankfurter v2 (no API key required).")

    currencies_res = _cached_currencies()
    if not currencies_res.ok or not currencies_res.data:
        _cached_currencies.clear()
        st.error(currencies_res.error or "Unable to load currency list from Frankfurter.")
        if st.button("Retry Loading Currencies"):
            st.rerun()
        return

    currencies = currencies_res.data
    codes = [c["iso_code"] for c in currencies]
    name_map = {c["iso_code"]: f"{c['iso_code']} – {c['name']}" for c in currencies}

    default_base_idx = codes.index("EUR") if "EUR" in codes else 0
    default_target_idx = codes.index("USD") if "USD" in codes else min(1, len(codes) - 1)

    with st.form("currency_form"):
        col1, col2, col3 = st.columns(3)
        with col1:
            base_currency = st.selectbox(
                "Source Currency",
                options=codes,
                index=default_base_idx,
                format_func=lambda c: name_map[c],
            )
        with col2:
            target_currency = st.selectbox(
                "Destination Currency",
                options=codes,
                index=default_target_idx,
                format_func=lambda c: name_map[c],
            )
        with col3:
            amount = st.number_input("Amount", min_value=0.0, value=100.0, step=10.0)

        convert_btn = st.form_submit_button("Convert")

    if convert_btn:
        with st.spinner("Fetching reference exchange rate..."):
            conv_res = convert_currency(base_currency, target_currency, amount)
        if not conv_res.ok:
            st.error(conv_res.error)
        else:
            st.session_state["currency_result"] = conv_res.data

    res = st.session_state.get("currency_result")
    if res:
        st.subheader("Conversion Result")
        c1, c2, c3 = st.columns(3)
        c1.metric("Converted Amount", f"{res['converted_amount']:.2f} {res['target']}")
        c2.metric("Reference Rate", f"1 {res['base']} = {res['rate']:.4f} {res['target']}")
        c3.metric("Rate Date", res["date"])

        st.info(
            "Reference exchange rates are provided by Frankfurter from central bank data and "
            "are **not guaranteed bank or card rates**."
        )

def main() -> None:
    """Main Streamlit application entrypoint."""
    st.set_page_config(
        page_title="DayTrip – Smart City Explorer",
        page_icon="🧭",
        layout="wide",
    )
    _init_session_state()
    _apply_styles()

    page = _render_sidebar()

    if page == "Home":
        render_home_page()
    elif page == "City Explorer":
        render_city_explorer_page()
    elif page == "Route Planner":
        render_route_planner_page()
    elif page == "API Inspector":
        render_api_inspector_page()
    elif page == "API Settings":
        render_api_settings_page()
    elif page == "Weather":
        render_weather_page()
    elif page == "Currency Converter":
        render_currency_converter_page()



if __name__ == "__main__":
    main()
