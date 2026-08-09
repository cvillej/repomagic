"""HTTP client for Zoekt webserver JSON API."""

from __future__ import annotations

import json
import urllib.error
import urllib.request
from typing import Any

from repomagic.config import Settings, get_settings


class ZoektClient:
    """Thin wrapper around zoekt-webserver ``/api/search`` and ``/api/list``."""

    def __init__(self, base_url: str, *, timeout_seconds: float = 30.0) -> None:
        self.base_url = base_url.rstrip("/")
        self.timeout_seconds = timeout_seconds

    def search(
        self,
        query: str,
        *,
        opts: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        body: dict[str, Any] = {"Q": query}
        if opts:
            body["Opts"] = opts
        return self._post_json("/api/search", body)

    def list_repos(self, query: str = "") -> dict[str, Any]:
        body: dict[str, Any] = {"Q": query} if query else {}
        return self._post_json("/api/list", body)

    def is_available(self) -> bool:
        request = urllib.request.Request(f"{self.base_url}/")
        try:
            with urllib.request.urlopen(request, timeout=self.timeout_seconds) as response:
                return 200 <= response.status < 500
        except (urllib.error.URLError, TimeoutError, OSError):
            return False

    def _post_json(self, path: str, body: dict[str, Any]) -> dict[str, Any]:
        payload = json.dumps(body).encode("utf-8")
        request = urllib.request.Request(
            f"{self.base_url}{path}",
            data=payload,
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urllib.request.urlopen(request, timeout=self.timeout_seconds) as response:
            raw = response.read()
        parsed = json.loads(raw)
        if not isinstance(parsed, dict):
            msg = f"Unexpected Zoekt response type from {path}: {type(parsed)!r}"
            raise TypeError(msg)
        return parsed


def create_zoekt_client(
    *,
    settings: Settings | None = None,
    base_url: str | None = None,
) -> ZoektClient:
    active_settings = settings or get_settings()
    return ZoektClient(base_url or active_settings.zoekt_url)


__all__ = ["ZoektClient", "create_zoekt_client"]
