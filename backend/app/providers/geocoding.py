import logging

import httpx
from fastapi import HTTPException

from app.providers.api_keys import ProviderApiKeyRegistry

logger = logging.getLogger("what_can_i_do.geocoding")
GEOCODING_URL = "https://maps.googleapis.com/maps/api/geocode/json"


def reverse_geocode(*, latitude: float, longitude: float, api_keys: ProviderApiKeyRegistry) -> str:
    keys = api_keys.available_keys("google_maps")
    if not keys:
        raise HTTPException(status_code=503, detail="Google Maps is not configured for address lookup.")

    last_status = None
    for key in keys:
        try:
            response = httpx.get(
                GEOCODING_URL,
                params={"latlng": f"{latitude},{longitude}", "key": key},
                timeout=10.0,
            )
            response.raise_for_status()
            data = response.json()
            if data.get("status") == "OK" and data.get("results"):
                return data["results"][0]["formatted_address"]
            if data.get("status") == "ZERO_RESULTS":
                raise HTTPException(status_code=404, detail="Google Maps could not find a readable address for this location.")
            if data.get("status") == "REQUEST_DENIED":
                logger.warning("reverse_geocode_denied; enable_geocoding_api")
                raise HTTPException(status_code=503, detail="Readable addresses need the Google Geocoding API enabled. You can still enter a locality manually.")
            if data.get("status") == "OVER_QUERY_LIMIT":
                raise HTTPException(status_code=429, detail="Google Geocoding API quota was reached. You can still enter a locality manually.")
            logger.warning("reverse_geocode_unavailable status=%s", data.get("status"))
            raise HTTPException(status_code=502, detail="Google Maps could not resolve this location to an address.")
        except httpx.TimeoutException as exc:
            raise HTTPException(status_code=504, detail="Google Maps address lookup timed out.") from exc
        except httpx.HTTPStatusError as exc:
            last_status = exc.response.status_code
            logger.warning("reverse_geocode_http_error status=%s", last_status)
            if last_status in {401, 403}:
                raise HTTPException(status_code=503, detail="Readable addresses need the Google Geocoding API enabled and allowed for this key. You can still enter a locality manually.") from exc
            if last_status == 429:
                raise HTTPException(status_code=429, detail="Google Geocoding API quota was reached. You can still enter a locality manually.") from exc
            raise HTTPException(status_code=502, detail="Google Maps address lookup failed.") from exc
        except httpx.HTTPError as exc:
            logger.warning("reverse_geocode_network_error error_type=%s", type(exc).__name__)
            raise HTTPException(status_code=502, detail="Google Maps address lookup is temporarily unavailable.") from exc

    logger.warning("reverse_geocode_keys_unavailable status=%s", last_status)
    raise HTTPException(status_code=503, detail="Google Maps address lookup is unavailable. Check the Geocoding API and key restrictions.")
