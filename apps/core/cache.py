import time
from django.core.cache.backends.locmem import LocMemCache
from django.core.cache.backends.redis import RedisCache


class ResilientRedisCache(RedisCache):
    """
    Backend de cache Redis industriel (DevSecOps-Optimus) avec Circuit-Breaker intégré :
    - Utilise Redis (partagé entre tous les workers Gunicorn/ASGI) dès qu'il est joignable.
    - Si Redis est injoignable (mode hors-ligne, conteneur arrêté, panne réseau), bascule
      automatiquement et sans erreur sur un `LocMemCache` en RAM locale pendant 30 secondes
      avant de retenter Redis.
    """

    _circuit_open_until: float = 0.0
    _cooldown_seconds: float = 30.0

    def __init__(self, server, params):
        options = dict(params.get("OPTIONS") or {})
        options.setdefault("socket_connect_timeout", 0.5)
        options.setdefault("socket_timeout", 0.5)
        options.setdefault("retry_on_timeout", False)
        params = dict(params)
        params["OPTIONS"] = options
        super().__init__(server, params)
        self._fallback = LocMemCache("inithub-optimus-fallback", params)

    def _is_circuit_open(self) -> bool:
        return time.monotonic() < self._circuit_open_until

    def _trip_circuit(self) -> None:
        self._circuit_open_until = time.monotonic() + self._cooldown_seconds

    def get(self, key, default=None, version=None):
        if not self._is_circuit_open():
            try:
                return super().get(key, default=default, version=version)
            except Exception:
                self._trip_circuit()
        return self._fallback.get(key, default=default, version=version)

    def set(self, key, value, timeout=None, version=None):
        self._fallback.set(key, value, timeout=timeout, version=version)
        if not self._is_circuit_open():
            try:
                super().set(key, value, timeout=timeout, version=version)
            except Exception:
                self._trip_circuit()

    def delete(self, key, version=None):
        self._fallback.delete(key, version=version)
        if not self._is_circuit_open():
            try:
                return super().delete(key, version=version)
            except Exception:
                self._trip_circuit()
        return False

    def clear(self):
        self._fallback.clear()
        if not self._is_circuit_open():
            try:
                super().clear()
            except Exception:
                self._trip_circuit()

