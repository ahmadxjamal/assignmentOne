"""openrouteservice (HeiGIT) API integration for geocoding, POIs, and directions."""

from __future__ import annotations

from typing import Any

from config.settings import (
    ORS_BASE_URL,
    ORS_DIRECTIONS_ENDPOINT_TEMPLATE,
    ORS_GEOCODE_ENDPOINT,
    ORS_POI_ENDPOINT,
    get_ors_api_key,
    is_ors_key_configured,
)
from services.api_client import ApiResult, make_request

PROVIDER_NAME = "openrouteservice"

ORS_PROFILES: dict[str, str] = {
    "driving-car": "Driving (Car)",
    "foot-walking": "Walking",
    "cycling-regular": "Cycling",
}

POI_CATEGORY_GROUPS: dict[int, str] = {
    620: "Tourism & Attractions",
    220: "Historic Sites",
    130: "Arts & Culture",
    260: "Leisure & Entertainment",
    560: "Restaurants & Cafes",
    330: "Parks & Nature",
}


def _resolve_key_or_error(api_key: str | None) -> tuple[str | None, ApiResult | None]:
    """Return a valid API key or a ready-to-return error ApiResult."""
    key = (api_key if api_key is not None else get_ors_api_key()).strip()
    if not is_ors_key_configured(key):
        return None, ApiResult(
            ok=False,
            data=None,
            error="openrouteservice API key is not configured. Add your key in API Settings.",
        )
    return key, None


def _auth_headers(api_key: str, *, json_body: bool = False) -> dict[str, str]:
    """Build standard HeiGIT authorization headers."""
    headers = {
        "Authorization": api_key,
        "Accept": "application/json",
    }
    if json_body:
        headers["Content-Type"] = "application/json"
    return headers


def geocode_place(
    query: str,
    size: int = 5,
    *,
    api_key: str | None = None,
    requester: Any = None,
) -> ApiResult:
    """Resolve a city or place query into coordinates via Pelias geocoding."""
    cleaned = query.strip()
    if not cleaned:
        return ApiResult(ok=False, data=None, error="Please enter a location name to search.")

    key, err_result = _resolve_key_or_error(api_key)
    if err_result is not None:
        return err_result

    url = f"{ORS_BASE_URL}{ORS_GEOCODE_ENDPOINT}"
    result = make_request(
        PROVIDER_NAME,
        "GET",
        url,
        params={"text": cleaned, "size": int(size)},
        headers=_auth_headers(key),
        requester=requester,
    )
    if not result.ok:
        return result

    payload = result.data
    if not isinstance(payload, dict) or not isinstance(payload.get("features"), list):
        return ApiResult(
            ok=False,
            data=None,
            status_code=result.status_code,
            error="Unexpected geocoding response structure from openrouteservice.",
            response_time_ms=result.response_time_ms,
        )

    places: list[dict[str, Any]] = []
    for feature in payload["features"]:
        if not isinstance(feature, dict):
            continue
        geom = feature.get("geometry") or {}
        coords = geom.get("coordinates") or []
        props = feature.get("properties") or {}
        if not isinstance(coords, list) or len(coords) < 2:
            continue

        lon, lat = float(coords[0]), float(coords[1])
        name = props.get("name") or props.get("locality") or props.get("label") or cleaned
        label = props.get("label") or ", ".join(
            str(p) for p in (name, props.get("region"), props.get("country")) if p
        )
        places.append(
            {
                "name": name,
                "label": label,
                "country": props.get("country", ""),
                "region": props.get("region", ""),
                "county": props.get("county", ""),
                "locality": props.get("locality", ""),
                "layer": props.get("layer", ""),
                "longitude": lon,
                "latitude": lat,
            }
        )

    return ApiResult(
        ok=True,
        data=places,
        status_code=result.status_code,
        response_time_ms=result.response_time_ms,
    )


def _extract_poi_category(props: dict[str, Any]) -> str:
    """Extract a readable category label from openpoiservice properties."""
    category_ids = props.get("category_ids")
    if isinstance(category_ids, dict) and category_ids:
        first_meta = next(iter(category_ids.values()))
        if isinstance(first_meta, dict):
            cat_name = first_meta.get("category_name") or first_meta.get("category_group")
            if cat_name:
                return str(cat_name).replace("_", " ").title()

    for key in ("category", "category_group"):
        val = props.get(key)
        if val:
            return str(val).replace("_", " ").title()
    return "Point of Interest"


def _extract_poi_address(osm_tags: dict[str, Any], props: dict[str, Any]) -> str:
    """Build a short address string from OSM tags if available."""
    street = osm_tags.get("addr:street") or props.get("street") or ""
    number = osm_tags.get("addr:housenumber") or ""
    city = osm_tags.get("addr:city") or ""
    street_part = f"{street} {number}".strip()
    parts = [p for p in (street_part, city) if p]
    return ", ".join(parts)


def search_pois(
    longitude: float,
    latitude: float,
    *,
    buffer_meters: int = 1500,
    category_group_ids: list[int] | None = None,
    limit: int = 20,
    api_key: str | None = None,
    requester: Any = None,
) -> ApiResult:
    """Retrieve nearby points of interest around coordinates via openpoiservice."""
    key, err_result = _resolve_key_or_error(api_key)
    if err_result is not None:
        return err_result

    url = f"{ORS_BASE_URL}{ORS_POI_ENDPOINT}"
    body: dict[str, Any] = {
        "request": "pois",
        "geometry": {
            "geojson": {
                "type": "Point",
                "coordinates": [float(longitude), float(latitude)],
            },
            "buffer": int(buffer_meters),
        },
        "limit": int(limit),
    }
    if category_group_ids:
        body["filters"] = {"category_group_ids": [int(cid) for cid in category_group_ids]}

    result = make_request(
        PROVIDER_NAME,
        "POST",
        url,
        json_body=body,
        headers=_auth_headers(key, json_body=True),
        requester=requester,
    )
    if not result.ok:
        return result

    payload = result.data
    # openpoiservice returns a GeoJSON FeatureCollection dict (or list of FeatureCollections in some setups).
    if isinstance(payload, list) and payload and isinstance(payload[0], dict):
        features = payload[0].get("features", [])
    elif isinstance(payload, dict) and isinstance(payload.get("features"), list):
        features = payload["features"]
    else:
        return ApiResult(
            ok=False,
            data=None,
            status_code=result.status_code,
            error="Unexpected POI response structure from openrouteservice.",
            response_time_ms=result.response_time_ms,
        )

    pois: list[dict[str, Any]] = []
    for feature in features:
        if not isinstance(feature, dict):
            continue
        geom = feature.get("geometry") or {}
        coords = geom.get("coordinates") or []
        if not isinstance(coords, list) or len(coords) < 2:
            continue

        props = feature.get("properties") or {}
        osm_tags = props.get("osm_tags") if isinstance(props.get("osm_tags"), dict) else {}
        category = _extract_poi_category(props)
        name = osm_tags.get("name") or props.get("name") or f"Unnamed {category}"

        pois.append(
            {
                "name": name,
                "category": category,
                "address": _extract_poi_address(osm_tags, props),
                "website": osm_tags.get("website") or osm_tags.get("url") or "",
                "opening_hours": osm_tags.get("opening_hours") or "",
                "distance_m": props.get("distance"),
                "longitude": float(coords[0]),
                "latitude": float(coords[1]),
            }
        )

    return ApiResult(
        ok=True,
        data=pois,
        status_code=result.status_code,
        response_time_ms=result.response_time_ms,
    )


def get_directions(
    start_lon: float,
    start_lat: float,
    end_lon: float,
    end_lat: float,
    *,
    profile: str = "driving-car",
    api_key: str | None = None,
    requester: Any = None,
) -> ApiResult:
    """Calculate a route between two coordinates using openrouteservice v2 directions."""
    if profile not in ORS_PROFILES:
        return ApiResult(ok=False, data=None, error=f"Unsupported transport profile: {profile}")

    key, err_result = _resolve_key_or_error(api_key)
    if err_result is not None:
        return err_result

    endpoint = ORS_DIRECTIONS_ENDPOINT_TEMPLATE.format(profile=profile)
    url = f"{ORS_BASE_URL}{endpoint}"
    body = {
        "coordinates": [
            [float(start_lon), float(start_lat)],
            [float(end_lon), float(end_lat)],
        ]
    }

    result = make_request(
        PROVIDER_NAME,
        "POST",
        url,
        json_body=body,
        headers=_auth_headers(key, json_body=True),
        requester=requester,
    )
    if not result.ok:
        return result

    payload = result.data
    routes = payload.get("routes") if isinstance(payload, dict) else None
    if not isinstance(routes, list) or not routes:
        return ApiResult(
            ok=False,
            data=None,
            status_code=result.status_code,
            error="No route was returned between the selected locations.",
            response_time_ms=result.response_time_ms,
        )

    route = routes[0] if isinstance(routes[0], dict) else {}
    summary = route.get("summary") if isinstance(route.get("summary"), dict) else {}
    segments = route.get("segments") if isinstance(route.get("segments"), list) else []
    raw_steps = segments[0].get("steps", []) if segments and isinstance(segments[0], dict) else []

    steps: list[dict[str, Any]] = []
    for step in raw_steps:
        if not isinstance(step, dict):
            continue
        steps.append(
            {
                "instruction": step.get("instruction", ""),
                "name": step.get("name", ""),
                "distance_m": step.get("distance"),
                "duration_s": step.get("duration"),
            }
        )

    structured = {
        "profile": profile,
        "profile_label": ORS_PROFILES[profile],
        "distance_m": summary.get("distance"),
        "duration_s": summary.get("duration"),
        "steps": steps,
    }
    return ApiResult(
        ok=True,
        data=structured,
        status_code=result.status_code,
        response_time_ms=result.response_time_ms,
    )


def check_connection(api_key: str | None = None, requester: Any = None) -> ApiResult:
    """Verify the supplied openrouteservice API key using a live Pelias search request."""
    key, err_result = _resolve_key_or_error(api_key)
    if err_result is not None:
        return err_result

    return geocode_place("Berlin", size=1, api_key=key, requester=requester)
