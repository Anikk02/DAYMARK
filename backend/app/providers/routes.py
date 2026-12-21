import logging
import math
import re

import httpx
from fastapi import HTTPException

from app.providers.api_keys import ProviderApiKeyRegistry

logger = logging.getLogger("what_can_i_do.routes_provider")
ROUTES_URL = "https://routes.googleapis.com/directions/v2:computeRoutes"


def estimate_leg_minutes(*, origin: dict, destination: dict, travel_mode: str, api_keys: ProviderApiKeyRegistry) -> int | None:
    """Return a Google Routes duration estimate, or None when unavailable."""
    keys = api_keys.available_keys("google_maps")
    if not keys:
        return None
    try:
        response = httpx.post(
            ROUTES_URL,
            headers={"Content-Type": "application/json", "X-Goog-Api-Key": keys[0], "X-Goog-FieldMask": "routes.duration"},
            json={"origin": origin, "destination": destination, "travelMode": travel_mode, "languageCode": "en"},
            timeout=10.0,
        )
        response.raise_for_status()
        routes = response.json().get("routes", [])
        if not routes:
            return None
        seconds = int(re.sub(r"[^0-9]", "", routes[0].get("duration", "0s")) or 0)
        return math.ceil(seconds / 60)
    except (httpx.HTTPError, ValueError, TypeError) as exc:
        logger.warning("route_duration_unavailable error_type=%s", type(exc).__name__)
        return None


def route_plan_legs(*, stops: list[dict], places_by_id: dict[str, dict],
                    location: str, latitude: float | None, longitude: float | None,
                    travel_mode: str, api_keys: ProviderApiKeyRegistry) -> list[int | None]:
    origin = {"location": {"latLng": {"latitude": latitude, "longitude": longitude}}} if latitude is not None and longitude is not None else {"address": location}
    legs = []
    for stop in stops:
        place = places_by_id[stop["place_id"]]
        if place.get("latitude") is None or place.get("longitude") is None:
            legs.append(None)
            origin = {"address": place.get("address") or place["name"]}
            continue
        destination = {"location": {"latLng": {"latitude": place["latitude"], "longitude": place["longitude"]}}}
        legs.append(estimate_leg_minutes(origin=origin, destination=destination, travel_mode=travel_mode, api_keys=api_keys))
        origin = destination
    return legs
