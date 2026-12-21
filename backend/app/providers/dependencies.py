import json
from functools import lru_cache

from app.core.config import settings
from app.providers.api_keys import ProviderApiKeyRegistry


def _parse_provider_keys() -> dict[str, list[str]]:
    configured: dict[str, list[str]] = {}
    if settings.provider_api_keys.strip():
        try:
            raw = json.loads(settings.provider_api_keys)
        except json.JSONDecodeError as exc:
            raise ValueError("PROVIDER_API_KEYS must be valid JSON") from exc
        if not isinstance(raw, dict):
            raise ValueError("PROVIDER_API_KEYS must be a JSON object keyed by provider")
        for provider, values in raw.items():
            if isinstance(values, str):
                values = [values]
            if not isinstance(values, list) or not all(isinstance(value, str) for value in values):
                raise ValueError(f"PROVIDER_API_KEYS entry '{provider}' must be a string or list of strings")
            configured[str(provider)] = [value.strip() for value in values if value.strip()]

    configured.setdefault("google_maps", [v.strip() for v in settings.google_maps_api_keys.split(",") if v.strip()] or ([settings.google_maps_api_key] if settings.google_maps_api_key.strip() else []))
    configured.setdefault("openrouter", [v.strip() for v in settings.openrouter_api_keys.split(",") if v.strip()] or ([settings.openrouter_api_key] if settings.openrouter_api_key.strip() else []))
    return configured


@lru_cache(maxsize=1)
def get_provider_api_keys() -> ProviderApiKeyRegistry:
    return ProviderApiKeyRegistry(_parse_provider_keys())
