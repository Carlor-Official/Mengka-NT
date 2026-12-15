from __future__ import annotations

import asyncio
import hmac
import json
import uuid
from typing import Any, Callable

from .common import (
    API_CONTRACTS,
    EventBus,
    ReplySeqTracker,
    build_reply_call,
    parse_action_result,
    validate_action,
    validate_identity,
)
from .errors import SDKError


def _require_websockets():
    try:
        import websockets  # type: ignore
        return websockets
    except ImportError as exc:
        raise ImportError(
            "WebSocket transports require the optional dependency: pip install 'mengka-sdk[ws]' (or pip install websockets)"
        ) from exc


class _WSSessionBase:
    def __init__(self) -> None:
        self._bus = EventBus()
        self._reply_seq = ReplySeqTracker()
        self._pending: dict[str, asyncio.Future[Any]] = {}
        self._ws: Any = None
        self.ready = False

    def on(self, name: str, handler: Callable[..., Any] | None = None):
        return self._bus.on(name, handler)

    def off(self, name: str, handler: Callable[..., Any]) -> None:
        self._bus.off(name, handler)

    def _receive(self, message: dict[str, Any]) -> None:
        mtype = message.get("type")
        if mtype == "action_result":
            fut = self._pending.pop(message.get("id"), None)
            if fut and not fut.done():
                try:
                    fut.set_result(parse_action_result(message))
                except Exception as exc:
                    fut.set_exception(exc)
        elif mtype == "event" and isinstance(message.get("data"), dict):
            data = message["data"]
            self._bus.dispatch("event", data)
            post_type = data.get("post_type")
            if isinstance(post_type, str) and post_type != "event":
                self._bus.dispatch(post_type, data)

    def _disconnect(self, error: SDKError) -> None:
        self.ready = False
        for fut in list(self._pending.values()):
            if not fut.done():
                fut.set_exception(error)
        self._pending.clear()
        self._bus.dispatch("disconnected", error)

    async def call(self, action: str, params: dict[str, Any] | None = None, *, timeout: float = 30.0) -> Any:
        value = validate_action(action, params, "ws")
        if not self.ready or self._ws is None:
            raise SDKError("Connection is not ready")
        req_id = str(uuid.uuid4())
        fut: asyncio.Future[Any] = asyncio.get_running_loop().create_future()
        self._pending[req_id] = fut
        try:
            await self._ws.send(json.dumps({"type": "action", "id": req_id, "action": action, "params": value}, ensure_ascii=False))
        except Exception as exc:
            self._pending.pop(req_id, None)
            raise SDKError("Transport write failed; request may have executed", code="TRANSPORT", uncertain=True) from exc
        try:
            return await asyncio.wait_for(fut, timeout=timeout)
        except asyncio.TimeoutError as exc:
            self._pending.pop(req_id, None)
            raise SDKError("Action timed out; check actual state before retrying", code="TIMEOUT", uncertain=True) from exc

    async def reply(
        self,
        event: dict[str, Any],
        content: str | dict[str, Any] | list[dict[str, Any]],
        *,
        timeout: float = 30.0,
    ) -> Any:
        action, params = build_reply_call(event, content, self._reply_seq)
        return await self.call(action, params, timeout=timeout)

    def __getattr__(self, name: str) -> Any:
        if name in API_CONTRACTS:
            def _action(params: dict[str, Any] | None = None, *, timeout: float = 30.0, **kwargs: Any) -> Any:
                merged = dict(params or {})
                merged.update(kwargs)
                return self.call(name, merged, timeout=timeout)

            return _action
        raise AttributeError(name)


class ForwardWSClient(_WSSessionBase):
    """Forward WebSocket client connecting to Mengka-NT plugin service (Protocol v3.1)."""

    def __init__(
        self,
        *,
        url: str | None = None,
        host: str = "127.0.0.1",
        port: int = 3001,
        token: str,
        name: str,
        version: str,
        author: str,
        permissions: dict[str, bool] | None = None,
        handshake_timeout: float = 10.0,
    ) -> None:
        super().__init__()
        if not isinstance(token, str) or not token:
            raise ValueError("token is required")
        self._info = validate_identity(name=name, version=version, author=author, permissions=permissions)
        self._token = token
        self._url = url or f"ws://{host}:{port}/"
        self._handshake_timeout = handshake_timeout
        self._loop_task: asyncio.Task[None] | None = None

    async def connect(self) -> ForwardWSClient:
        websockets = _require_websockets()
        ws = await websockets.connect(self._url, max_size=16 * 1024 * 1024)
        self._ws = ws
        await ws.send(json.dumps({"type": "auth", "token": self._token, **self._info}, ensure_ascii=False))
        raw = await asyncio.wait_for(ws.recv(), timeout=self._handshake_timeout)
        msg = json.loads(raw)
        if msg.get("type") != "auth_ok":
            await ws.close()
            raise SDKError(str(msg.get("message") or "Authentication failed"), code="AUTH_FAILED")
        self.ready = True
        self._bus.dispatch("ready")
        self._loop_task = asyncio.create_task(self._pump(ws))
        return self

    async def _pump(self, ws: Any) -> None:
        try:
            async for raw in ws:
                self._receive(json.loads(raw))
        except Exception:
            pass
        finally:
            if self._ws is ws:
                self._ws = None
                self._disconnect(SDKError("Connection closed", code="DISCONNECTED", uncertain=True))

    async def close(self) -> None:
        if self._loop_task and not self._loop_task.done():
            self._loop_task.cancel()
        if self._ws is not None:
            ws, self._ws = self._ws, None
            await ws.close()
        self._disconnect(SDKError("Connection closed", code="DISCONNECTED", uncertain=True))


class ReverseWSServer(_WSSessionBase):
    """Reverse WebSocket server accepting Mengka-NT framework connections (Protocol v3.1)."""

    def __init__(
        self,
        *,
        host: str = "127.0.0.1",
        port: int = 3002,
        path: str = "/",
        token: str,
        name: str,
        version: str,
        author: str,
        permissions: dict[str, bool] | None = None,
        handshake_timeout: float = 10.0,
    ) -> None:
        super().__init__()
        if not isinstance(token, str) or not token:
            raise ValueError("token is required")
        self._info = validate_identity(name=name, version=version, author=author, permissions=permissions)
        self._host = host
        self._port = port
        self._path = path or "/"
        self._token = token
        self._handshake_timeout = handshake_timeout
        self._server: Any = None

    async def listen(self) -> ReverseWSServer:
        websockets = _require_websockets()
        expected = f"Bearer {self._token}"

        async def _handler(ws: Any) -> None:
            req_path = getattr(getattr(ws, "request", None), "path", None) or getattr(ws, "path", "/")
            headers = getattr(getattr(ws, "request", None), "headers", None) or getattr(ws, "request_headers", {})
            auth = headers.get("Authorization") or headers.get("authorization") or ""
            if req_path != self._path or not hmac.compare_digest(auth, expected) or self._ws is not None:
                await ws.close(code=1008, reason="Forbidden")
                return
            self._ws = ws
            identified = False
            try:
                while not self.ready:
                    raw = await asyncio.wait_for(ws.recv(), timeout=self._handshake_timeout)
                    msg = json.loads(raw)
                    if msg.get("type") == "ready" and not identified:
                        identified = True
                        await ws.send(json.dumps({"type": "plugin_info", **self._info}, ensure_ascii=False))
                    elif msg.get("type") == "plugin_info_ok" and identified:
                        self.ready = True
                        self._bus.dispatch("ready")
                async for raw in ws:
                    self._receive(json.loads(raw))
            except Exception:
                pass
            finally:
                if self._ws is ws:
                    self._ws = None
                    self._disconnect(SDKError("Connection closed", code="DISCONNECTED", uncertain=True))

        self._server = await websockets.serve(_handler, self._host, self._port, max_size=16 * 1024 * 1024)
        return self

    async def close(self) -> None:
        if self._ws is not None:
            await self._ws.close()
        if self._server is not None:
            self._server.close()
            await self._server.wait_closed()
            self._server = None


def create_api(**kwargs: Any) -> ForwardWSClient:
    return ForwardWSClient(**kwargs)


def create_reverse_api(**kwargs: Any) -> ReverseWSServer:
    return ReverseWSServer(**kwargs)
