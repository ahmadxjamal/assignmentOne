# DayTrip – Smart City Explorer

A lightweight Python and Streamlit web application built for a **Web Services Technologies** course assignment. It demonstrates real-time consumption of multiple public RESTful APIs, JSON parsing, environment-based API key configuration, HTTP error handling, and live API inspection.

---

## Group Members

| Member | Name | Student ID |
|---|---|---|
| 1 | `Ahmad Jamal` | `1202684` |
| 2 | `Essa Hannoun` | `1210871` |


**Course:** COM4381 Web Services Technologies, Birzeit University, 1st Semester 2026/2027, Project 1

---

## Example Scenario: Planning a Day Trip

1. **City Explorer:** search for a city and find nearby attractions.
2. **Weather:** check the forecast and decide between indoor and outdoor activities.
3. **Route Planner:** get the distance and travel time to a chosen place.
4. **Currency Converter:** convert the trip budget to the local currency.
5. **API Inspector:** review the REST requests behind these steps.

---

## Project Purpose

The goal of this project is to demonstrate practical REST API integration in Python:

- Sending `GET` and `POST` HTTP requests using a shared request client.
- Handling query parameters, JSON request bodies, and `Authorization` headers.
- Parsing nested JSON and GeoJSON API responses safely.
- Handling HTTP errors (`400`, `401`, `403`, `404`, `429`, `5xx`), timeouts, invalid JSON, and connection failures gracefully.
- Inspecting outgoing REST requests, response status codes, timings, and payloads through a built-in **API Inspector**.

---

## Technologies Used

- **Python 3.11+** (tested with Python 3.12)
- **Streamlit** – web user interface
- **Requests** – HTTP client for REST API calls
- **python-dotenv** – local `.env` configuration management
- **json** (Python standard library) – JSON parsing and formatting
- **Plotly** – daily temperature forecast chart
- **Pytest** – automated unit testing

---

## Approved API Providers & Roles

| API Provider | Role in DayTrip | Authentication | Host / Endpoints Used |
|---|---|---|---|
| **Open-Meteo** | City geocoding & 5-day weather forecast | None required | `GET https://geocoding-api.open-meteo.com/v1/search`<br>`GET https://api.open-meteo.com/v1/forecast` |
| **openrouteservice (HeiGIT)** | City geocoding, nearby POIs, and route directions | `Authorization` HTTP header (personal API key) | `GET https://api.heigit.org/pelias/v1/search`<br>`POST https://api.heigit.org/openpoiservice/v0/pois`<br>`POST https://api.heigit.org/openrouteservice/v2/directions/{profile}/json` |
| **Frankfurter (v2)** | Supported currencies & reference exchange rates | None required | `GET https://api.frankfurter.dev/v2/currencies`<br>`GET https://api.frankfurter.dev/v2/rates` |

---

## Application Features

1. **Home** – Project overview, approved API summary, navigation guide, and API key configuration status.
2. **City Explorer** – Search for a city using openrouteservice Pelias geocoding, view coordinates and location details, and discover nearby points of interest using openpoiservice.
3. **Weather** – View current temperature, weather conditions, and a 5-day forecast from Open-Meteo, paired with a rule-based outdoor/indoor activity suggestion.
4. **Route Planner** – Calculate route distance, estimated duration, and step summary between two locations with selectable transport profiles (`driving-car`, `foot-walking`, `cycling-regular`).
5. **Currency Converter** – Convert amounts between supported currencies using Frankfurter v2 reference exchange rates (clearly labeled as reference rates, not guaranteed bank or card rates).
6. **API Inspector** – Automatically records every outgoing API call (success or failure) in Streamlit session state, showing provider, HTTP method, endpoint, status code, response time, full URL, query parameters, request body, response JSON, and error details while redacting sensitive headers and keys.
7. **API Settings** – Configure, save (to `.env`), update, and test your personal openrouteservice API key without editing Python source code.

---

## Installation Instructions

1. Clone the repository and open the `assignment1` folder:
   ```bash
   git clone https://github.com/ahmadxjamal/Test.git
   cd Test/assignment1
   ```
2. Create and activate a virtual environment (if not already active):

   **Windows (PowerShell):**
   ```powershell
   python -m venv .venv
   .\.venv\Scripts\Activate.ps1
   ```

   **macOS / Linux:**
   ```bash
   python3 -m venv .venv
   source .venv/bin/activate
   ```

3. Install dependencies:
   ```bash
   pip install -r requirements.txt
   ```

---

## Configuring the openrouteservice API Key

Only **openrouteservice** requires an API key (Open-Meteo and Frankfurter require no key).

1. Register for a free personal key at **[https://account.heigit.org/](https://account.heigit.org/)**.
2. Configure the key using either method:
   - **Option A (via UI):** Run the app, open **API Settings** in the sidebar, paste your key, click **Save Key**, and click **Test Connection**.
   - **Option B (via `.env` file):** Copy `.env.example` to `.env` and set your key:
     ```env
     OPENROUTESERVICE_API_KEY=your_key_here
     ```
3. Never commit your `.env` file or real API key to GitHub. `.env` is already listed in `.gitignore`.

---

## How to Run the Application

From the `assignment1` folder:

```bash
streamlit run app.py
```

Then open the local URL printed by Streamlit in your browser (typically `http://localhost:8501`).

---

## How to Run Tests

Run the pytest suite from the `assignment1` folder:

```bash
pytest -v
```

---

## REST Requests (for Postman)

| # | Method | URL | Notes |
|---|---|---|---|
| 1 | GET | `https://geocoding-api.open-meteo.com/v1/search?name=Ramallah&count=5` | City to coordinates |
| 2 | GET | `https://api.open-meteo.com/v1/forecast?latitude=31.90&longitude=35.20&current=temperature_2m,weather_code&daily=temperature_2m_max,temperature_2m_min&timezone=auto` | JSON; add `&format=csv` for CSV |
| 3 | GET | `https://api.heigit.org/pelias/v1/search?text=Ramallah&size=5` | Header `Authorization: <your key>`; returns GeoJSON |
| 4 | POST | `https://api.heigit.org/openpoiservice/v0/pois` | Header `Authorization`; JSON body below |
| 5 | POST | `https://api.heigit.org/openrouteservice/v2/directions/driving-car/json` | Header `Authorization`; replace `/json` with `/geojson` or `/gpx` for other representations |
| 6 | GET | `https://api.frankfurter.dev/v2/currencies` | Supported currencies |
| 7 | GET | `https://api.frankfurter.dev/v2/rates?base=EUR&quotes=USD` | JSON; use `/v2/rates.csv` for CSV |

Body for request 4:

```json
{
  "request": "pois",
  "geometry": {
    "geojson": { "type": "Point", "coordinates": [35.2063, 31.9038] },
    "buffer": 1500
  },
  "limit": 20
}
```

Body for request 5 (coordinates are `[longitude, latitude]`):

```json
{ "coordinates": [[35.2063, 31.9038], [35.2342, 31.7767]] }
```

---

## API Inspector Overview

The **API Inspector** page is built for live demonstration of REST concepts:

- Every call made through `services/api_client.py` is logged automatically in `st.session_state["api_logs"]`.
- Displays a summary table with **API Provider**, **HTTP Method**, **Endpoint**, **Status Code**, **Response Time**, and **Request Time**.
- Selecting any request reveals the **Full Request URL**, **HTTP Method**, **Query Parameters**, **Request Body**, **Response Status Code**, **Response Time (ms)**, **Response JSON**, and **Error Message** (if failed).
- Sensitive headers (`Authorization`) and credential values are automatically replaced with `***REDACTED***`.
