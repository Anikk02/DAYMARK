from threading import Lock
from time import monotonic


class _ApiKeyPool:
    def __init__(self, keys: list[str], cooldown_seconds: int = 60):
        self._keys = tuple(dict.fromkeys(key.strip() for key in keys if key and key.strip()))
        self._cooldown_seconds = max(1, cooldown_seconds)
        self._cooldowns: dict[str, float] = {}
        self._cursor = 0
        self._lock = Lock()

    def available_keys(self) -> tuple[str, ...]:
        with self._lock:
            now = monotonic()
            self._cooldowns = {key: until for key, until in self._cooldowns.items() if until > now}
            if not self._keys:
                return ()
            start = self._cursor % len(self._keys)
            ordered = self._keys[start:] + self._keys[:start]
            available = tuple(key for key in ordered if key not in self._cooldowns)
            if available:
                self._cursor = (start + 1) % len(self._keys)
            return available

    def mark_unavailable(self, key: str, cooldown_seconds: int | None = None) -> None:
        with self._lock:
            duration = self._cooldown_seconds if cooldown_seconds is None else max(1, cooldown_seconds)
            if key in self._keys:
                self._cooldowns[key] = monotonic() + duration


class ProviderApiKeyRegistry:
    """Provider-aware API key injection and selection.

    Each provider owns a separate round-robin pool. Keys never cross provider
    boundaries.
    """

    def __init__(self, provider_keys: dict[str, list[str]]):
        self._pools = {
            provider.strip().lower(): _ApiKeyPool(keys)
            for provider, keys in provider_keys.items()
            if provider.strip()
        }

    def available_keys(self, provider: str) -> tuple[str, ...]:
        pool = self._pools.get(provider.strip().lower())
        return pool.available_keys() if pool else ()

    def mark_unavailable(self, provider: str, key: str, cooldown_seconds: int | None = None) -> None:
        pool = self._pools.get(provider.strip().lower())
        if pool:
            pool.mark_unavailable(key, cooldown_seconds)

    def providers(self) -> tuple[str, ...]:
        return tuple(self._pools)
