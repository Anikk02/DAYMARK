import logging
import httpx
from fastapi import HTTPException

from app.providers.api_keys import ProviderApiKeyRegistry

logger = logging.getLogger("what_can_i_do.places")
PLACES_URL = "https://places.googleapis.com/v1/places:searchText"
FIELD_MASK = ",".join([
    "places.id", "places.displayName", "places.formattedAddress",
    "places.types", "places.googleMapsUri", "places.location",
])


def search_places(*, location: str, interests: list[str], setting: str, radius_m: int,
                  api_keys: ProviderApiKeyRegistry, latitude: float | None = None,
                  longitude: float | None = None) -> list[dict]:
    keys = api_keys.available_keys("google_maps")
    if not keys:
        logger.warning("places_search_unconfigured_or_keys_unavailable")
        raise HTTPException(status_code=503, detail="Place search is not configured or its API keys are temporarily unavailable.")

    intent = ", ".join(interests[:5]) if interests else "interesting activities and places to visit"
    setting_hint = "indoors" if setting == "indoor" else "outdoors" if setting == "outdoor" else ""
    query = f"{intent} {setting_hint}".strip()
    body = {"textQuery": query if latitude is not None else f"{query} near {location}".strip(), "pageSize": 10, "languageCode": "en"}
    if latitude is not None and longitude is not None:
        body["locationBias"] = {"circle": {"center": {"latitude": latitude, "longitude": longitude}, "radius": float(radius_m)}}

    data = None
    last_status = None
    for key in keys:
        try:
            response = httpx.post(PLACES_URL, headers={"Content-Type": "application/json", "X-Goog-Api-Key": key, "X-Goog-FieldMask": FIELD_MASK}, json=body, timeout=12.0)
            response.raise_for_status()
            data = response.json()
            break
        except httpx.TimeoutException as exc:
            logger.warning("places_search_timeout")
            raise HTTPException(status_code=504, detail="Place search timed out. Please try again.") from exc
        except httpx.HTTPStatusError as exc:
            last_status = exc.response.status_code
            logger.warning("places_search_provider_error status=%s", last_status)
            if last_status in {401, 403, 429}:
                api_keys.mark_unavailable("google_maps", key)
                continue
            raise HTTPException(status_code=502, detail="Place search provider returned an error.") from exc
        except httpx.HTTPError as exc:
            logger.warning("places_search_network_error error_type=%s", type(exc).__name__)
            raise HTTPException(status_code=502, detail="Place search is temporarily unavailable.") from exc

    if data is None:
        status_code = 429 if last_status == 429 else 502
        raise HTTPException(status_code=status_code, detail="Google Places keys are rate limited or unavailable; check key restrictions and API access.")

    places = []
    for item in data.get("places", []):
        coords = item.get("location") or {}
        places.append({
            "place_id": item.get("id", ""),
            "name": (item.get("displayName") or {}).get("text", "Unnamed place"),
            "address": item.get("formattedAddress"),
            "types": item.get("types", []),
            "maps_uri": item.get("googleMapsUri"),
            "latitude": coords.get("latitude"),
            "longitude": coords.get("longitude"),
            "attributions": item.get("attributions", []),
        })
    logger.info("places_search_completed result_count=%s", len(places))
    return places
