from __future__ import annotations

import asyncio
import json
import os
import re
import sys
import uuid
from pathlib import Path
from typing import Any, BinaryIO, Callable

from .common import (
    API_ACTIONS,
    API_CONTRACTS,
    EventBus,
    ReplySeqTracker,
    build_reply_call,
    parse_action_result,
    validate_action,
)
from .errors import SDKError

_PLUGIN_ID_RE = re.compile(r"^[a-z0-9]+(?:[._-][a-z0-9]+)*$")
_VERSION_RE = re.compile(r"^\d+\.\d+\.\d+(?:-[0-9A-Za-z.-]+)?$")
_INSTANCE_RE = re.compile(r"^[A-Za-z0-9._-]+$")


class NativePlugin:
    """Managed IPC (native-ipc-v1) client for Mengka-NT Unified Protocol v3.1."""

    def __init__(
        self,
        *,
        plugin_id: str,
        version: str,
        actions: list[str] | tuple[str, ...],
        connection_file: str | None = None,
        input_stream: BinaryIO | None = None,
        output_stream: BinaryIO | None = None,
        handshake_timeout: float = 10.0,
    ) -> None:
        if not isinstance(plugin_id, str) or not _PLUGIN_ID_RE.match(plugin_id):
            raise ValueError("plugin_id is required")
        if not isinstance(version, str) or not _VERSION_RE.match(version):
            raise ValueError("version must be semver")
        self._declared = set(actions or ())
        unknown = [a for a in self._declared if a not in API_ACTIONS]
        if unknown:
            raise ValueError(f"Manifest contains unknown actions: {unknown}")

        conn_path = connection_file or os.environ.get("MENGKA_PLUGIN_CONNECTION_FILE")
        self._connection: dict[str, Any] | None = None
        if conn_path:
            conn = json.loads(Path(conn_path).read_text(encoding="utf-8"))
            if (
                conn.get("schema") != 1
                or conn.get("transport") != "native-ipc-v1"
                or conn.get("framework_api") != "3.0.0"
                or not isinstance(conn.get("instance_id"), str)
                or not _INSTANCE_RE.match(conn["instance_id"])
                or not os.path.isabs(conn.get("data_directory") or "")
            ):
                raise ValueError("Unsupported managed connection file")
            self._connection = conn

        self.plugin_id = plugin_id
        self.version = version
        self.data_path = (self._connection or {}).get("data_directory") or os.environ.get("MENGKA_PLUGIN_DATA_DIR") or ""
        if self.data_path and not os.path.isabs(self.data_path):
            raise ValueError("Plugin data directory must be absolute")
        self.instance_id: str | None = (self._connection or {}).get("instance_id")

        self._input = input_stream if input_stream is not None else sys.stdin.buffer
        self._output = output_stream if output_stream is not None else sys.stdout.buffer
        self._handshake_timeout = handshake_timeout
        self._bus = EventBus()
        self._reply_seq = ReplySeqTracker()
        self._pending: dict[str, asyncio.Future[Any]] = {}
        self._reader_task: asyncio.Task[None] | None = None
        self._ready_event = asyncio.Event()
        self._ready_error: Exception | None = None
        self.ready = False
        self._closed = False

    def on(self, name: str, handler: Callable[..., Any] | None = None):
        return self._bus.on(name, handler)

    def off(self, name: str, handler: Callable[..., Any]) -> None:
        self._bus.off(name, handler)

    def _write_frame(self, payload: dict[str, Any]) -> None:
        raw = (json.dumps(payload, ensure_ascii=False) + "\n").encode("utf-8")
        self._output.write(raw)
        self._output.flush()

    async def start(self) -> NativePlugin:
        if self._closed:
            raise SDKError("IPC plugin already closed")
        self._write_frame(
            {
                "type": "hello",
                "api_version": "1",
                "framework_api": "3.0.0",
                "plugin_id": self.plugin_id,
                "version": self.version,
            }
        )
        self._reader_task = asyncio.create_task(self._read_loop())
        try:
            await asyncio.wait_for(self._ready_event.wait(), timeout=self._handshake_timeout)
        except asyncio.TimeoutError as exc:
            self.close()
            raise SDKError("IPC handshake timed out", code="TIMEOUT") from exc
        if self._ready_error is not None:
            err = self._ready_error
            self.close()
            raise err
        return self

    async def _read_loop(self) -> None:
        try:
            while not self._closed:
                line = await asyncio.to_thread(self._input.readline)
                if not line:
                    break
                if len(line) > 16 * 1024 * 1024:
                    raise SDKError("IPC frame too large")
                message = json.loads(line.decode("utf-8"))
                if not self.ready:
                    if (
                        message.get("type") != "ready"
                        or message.get("transport") != "native-ipc-v1"
                        or message.get("api_version") != "1"
                        or message.get("framework_api") != "3.0.0"
                        or message.get("plugin_id") != self.plugin_id
                        or (self._connection and message.get("instance_id") != self._connection.get("instance_id"))
                    ):
                        self._ready_error = SDKError("IPC ready identity mismatch")
                        self._ready_event.set()
                        return
                    self.ready = True
                    self._ready_event.set()
                    self._bus.dispatch("ready")
                else:
                    self._handle_message(message)
        except Exception as exc:
            if not self.ready:
                self._ready_error = exc if isinstance(exc, SDKError) else SDKError(str(exc))
                self._ready_event.set()
        finally:
            self._disconnect(SDKError("IPC closed", code="DISCONNECTED", uncertain=True))

    def _handle_message(self, message: dict[str, Any]) -> None:
        mtype = message.get("type")
        if mtype == "action_result":
            req_id = message.get("id")
            fut = self._pending.pop(req_id, None)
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
        if not self._ready_event.is_set():
            self._ready_error = error
            self._ready_event.set()
        self._bus.dispatch("disconnected", error)

    async def call(self, action: str, params: dict[str, Any] | None = None, *, timeout: float = 30.0) -> Any:
        if action not in self._declared:
            raise SDKError(f"Action is not declared: {action}")
        value = validate_action(action, params, "ipc")
        if not self.ready:
            raise SDKError("Connection is not ready")
        req_id = str(uuid.uuid4())
        fut: asyncio.Future[Any] = asyncio.get_running_loop().create_future()
        self._pending[req_id] = fut
        try:
            self._write_frame({"type": "action", "id": req_id, "action": action, "params": value})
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

    def close(self) -> None:
        self._closed = True
        if self._reader_task and not self._reader_task.done():
            self._reader_task.cancel()
        self._disconnect(SDKError("Connection closed", code="DISCONNECTED", uncertain=True))

    def __getattr__(self, name: str) -> Any:
        if name in API_CONTRACTS:
            def _action(params: dict[str, Any] | None = None, *, timeout: float = 30.0, **kwargs: Any) -> Any:
                merged = dict(params or {})
                merged.update(kwargs)
                return self.call(name, merged, timeout=timeout)

            return _action
        raise AttributeError(name)


def create_native_plugin(**kwargs: Any) -> NativePlugin:
    return NativePlugin(**kwargs)
