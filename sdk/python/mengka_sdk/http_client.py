from __future__ import annotations

import asyncio
import json
import urllib.error
import urllib.parse
import urllib.request
from typing import Any

from .common import API_CONTRACTS, ReplySeqTracker, build_reply_call, parse_action_result, validate_action
from .errors import SDKError


class _NoRedirectHandler(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        raise SDKError(f"HTTP redirects are not followed ({code})", code="TRANSPORT", uncertain=True, http_status=code)


class HTTPClient:
    """Zero-dependency HTTP client for Mengka-NT Unified Protocol v3.1 (POST /api/{action})."""

    def __init__(self, url: str, token: str, *, default_timeout: float = 30.0) -> None:
        parsed = urllib.parse.urlsplit(url)
        if parsed.scheme not in ("http", "https") or parsed.username or parsed.password or parsed.query or parsed.fragment:
            raise ValueError("Use an http/https URL without credentials or query token")
        if not isinstance(token, str) or not token:
            raise ValueError("token is required")
        self._base = url if url.endswith("/") else url + "/"
        self._token = token
        self._default_timeout = default_timeout
        self._opener = urllib.request.build_opener(_NoRedirectHandler())
        self._reply_seq = ReplySeqTracker()

    def call_sync(self, action: str, params: dict[str, Any] | None = None, *, timeout: float | None = None) -> Any:
        value = validate_action(action, params, "http")
        endpoint = urllib.parse.urljoin(self._base, f"api/{action}")
        body = json.dumps(value, ensure_ascii=False).encode("utf-8")
        req = urllib.request.Request(
            endpoint,
            data=body,
            method="POST",
            headers={
                "Authorization": f"Bearer {self._token}",
                "Content-Type": "application/json",
            },
        )
        t = self._default_timeout if timeout is None else timeout
        try:
            with self._opener.open(req, timeout=t) as resp:
                status = resp.status
                raw = resp.read()
        except urllib.error.HTTPError as exc:
            status = exc.code
            raw = exc.read()
        except SDKError:
            raise
        except Exception as exc:
            raise SDKError(
                f"HTTP request failed; request may have executed: {exc}",
                code="TRANSPORT",
                uncertain=True,
            ) from exc

        try:
            parsed = json.loads(raw.decode("utf-8"))
        except Exception as exc:
            raise SDKError(f"Invalid JSON response (HTTP {status})", code="TRANSPORT", http_status=status, uncertain=True) from exc

        if not (200 <= status < 300) and parsed.get("ok") is True:
            raise SDKError(f"HTTP {status}", http_status=status)
        return parse_action_result(parsed, http_status=status)

    async def call(self, action: str, params: dict[str, Any] | None = None, *, timeout: float | None = None) -> Any:
        return await asyncio.to_thread(self.call_sync, action, params, timeout=timeout)

    def reply_sync(
        self,
        event: dict[str, Any],
        content: str | dict[str, Any] | list[dict[str, Any]],
        *,
        timeout: float | None = None,
    ) -> Any:
        action, params = build_reply_call(event, content, self._reply_seq)
        return self.call_sync(action, params, timeout=timeout)

    async def reply(
        self,
        event: dict[str, Any],
        content: str | dict[str, Any] | list[dict[str, Any]],
        *,
        timeout: float | None = None,
    ) -> Any:
        action, params = build_reply_call(event, content, self._reply_seq)
        return await self.call(action, params, timeout=timeout)

    def __getattr__(self, name: str) -> Any:
        if name in API_CONTRACTS:
            def _action(params: dict[str, Any] | None = None, *, timeout: float | None = None, **kwargs: Any) -> Any:
                merged = dict(params or {})
                merged.update(kwargs)
                return self.call(name, merged, timeout=timeout)

            return _action
        raise AttributeError(name)


def create_http_api(*, url: str, token: str, default_timeout: float = 30.0) -> HTTPClient:
    return HTTPClient(url=url, token=token, default_timeout=default_timeout)
