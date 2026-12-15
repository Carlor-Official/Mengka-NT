from __future__ import annotations

import asyncio
import inspect
import json
from collections import OrderedDict
from pathlib import Path
from typing import Any, Callable

from .errors import SDKError

EVENT_PERMISSIONS: tuple[str, ...] = (
    "group_message",
    "friend_message",
    "group_event",
    "friend_event",
    "bot_online",
    "bot_offline",
    "system_event",
    "official_interaction",
    "official_guild",
)

_CONTRACTS_PATH = Path(__file__).with_name("contracts.json")
API_CONTRACTS: dict[str, dict[str, Any]] = json.loads(_CONTRACTS_PATH.read_text(encoding="utf-8"))
API_ACTIONS: tuple[str, ...] = tuple(API_CONTRACTS.keys())

_FORBIDDEN_NODE_KEYS = frozenset({"node_id", "nodeId", "node"})
_FORBIDDEN_DEVICE_KEYS = frozenset({"device_profile_id", "deviceProfileId", "device_profile", "deviceProfile"})
_FORBIDDEN_PROXY_KEYS = frozenset(
    {
        "proxy", "proxyEnabled", "proxy_enabled", "proxyType", "proxy_type",
        "proxy_url", "proxyUrl", "proxyHost", "proxyPort", "proxyUsername",
        "proxyPassword", "proxy_host", "proxy_port", "proxy_username", "proxy_password",
    }
)


def normalize_permissions(value: dict[str, bool] | None = None) -> dict[str, bool]:
    if value is None:
        return {}
    if not isinstance(value, dict):
        raise TypeError("permissions must be a dict")
    out: dict[str, bool] = {}
    for k, v in value.items():
        if k not in EVENT_PERMISSIONS or not isinstance(v, bool):
            raise TypeError(f"Invalid event permission: {k}")
        out[k] = v
    return out


def validate_identity(
    *,
    name: str,
    version: str,
    author: str,
    permissions: dict[str, bool] | None = None,
) -> dict[str, Any]:
    for key, val in (("name", name), ("version", version), ("author", author)):
        if not isinstance(val, str) or not val.strip():
            raise TypeError(f"{key} is required")
    return {
        "name": name,
        "version": version,
        "author": author,
        "permissions": normalize_permissions(permissions),
    }


def validate_action(action: str, params: dict[str, Any] | None, transport: str) -> dict[str, Any]:
    if action not in API_CONTRACTS:
        raise TypeError(f"Unknown action: {action}")
    contract = API_CONTRACTS[action]
    if contract.get("removed"):
        raise SDKError("该 API 已移除，暂不支持调用", code="API_REMOVED", status="removed", action=action)
    if params is None:
        params = {}
    if not isinstance(params, dict):
        raise TypeError("API params must be a dict")
    value = json.loads(json.dumps(params))
    if not isinstance(value, dict):
        raise TypeError("API params must serialize to a JSON object")
    allowed_ops = contract.get("allowedOperations")
    if allowed_ops is not None and value.get("operation") not in allowed_ops:
        raise SDKError("该 API 已移除，暂不支持调用", code="API_REMOVED", status="removed", action=action)
    if "client_type" in value:
        raise TypeError("client_type is no longer supported; use protocol_id")
    if any(k in value for k in _FORBIDDEN_NODE_KEYS):
        raise TypeError("Node selectors are no longer supported")
    if action in ("add_account", "update_account") and any(k in value for k in _FORBIDDEN_DEVICE_KEYS):
        raise TypeError("Device profile selectors are no longer supported; device profiles are managed automatically")
    if any(k in value for k in _FORBIDDEN_PROXY_KEYS):
        raise TypeError("Proxy routing is no longer supported")
    if contract.get("transport") == "ipc" and transport != "ipc":
        raise TypeError(f"{action} is only available to managed IPC plugins")
    for key in ("self_id", "protocol_id"):
        if key in value:
            v = value[key]
            if isinstance(v, bool) or not isinstance(v, int) or v < 0:
                raise TypeError(f"{key} must be a non-negative integer")
    return value


def parse_action_result(message: dict[str, Any], *, http_status: int | None = None) -> Any:
    if message.get("ok") is True:
        return message.get("data")
    raise SDKError(
        str(message.get("error") or "Action failed"),
        response=message,
        code=message.get("code"),
        status=message.get("status"),
        official_response=message.get("official_response"),
        required_level=message.get("requiredLevel"),
        current_level=message.get("currentLevel"),
        err_code=message.get("errCode"),
        http_status=http_status,
    )


class ReplySeqTracker:
    """Tracks per-msg_id incrementing msg_seq for Official Bot passive replies."""

    def __init__(self, max_size: int = 4096) -> None:
        self._max_size = max_size
        self._seq: OrderedDict[str, int] = OrderedDict()

    def next_seq(self, msg_id: str) -> int:
        if not msg_id:
            return 1
        seq = self._seq.get(msg_id, 0) + 1
        self._seq[msg_id] = seq
        self._seq.move_to_end(msg_id)
        while len(self._seq) > self._max_size:
            self._seq.popitem(last=False)
        return seq


def build_reply_call(
    event: dict[str, Any],
    content: str | dict[str, Any] | list[dict[str, Any]],
    tracker: ReplySeqTracker,
) -> tuple[str, dict[str, Any]]:
    if not isinstance(event, dict):
        raise TypeError("event dict is required for reply()")
    is_official = event.get("platform") == "official_bot" or event.get("protocol_id") in (9, 10)
    if is_official:
        scope = (
            event.get("scope")
            or ("group" if event.get("group_openid") else "channel" if event.get("channel_id") else "direct" if event.get("guild_id") else "c2c")
        )
        target = event.get("target") or (
            event.get("group_openid")
            if scope == "group"
            else event.get("channel_id")
            if scope == "channel"
            else event.get("guild_id")
            if scope == "direct"
            else event.get("user_openid")
        )
        if not target:
            raise TypeError("Official Bot event is missing target OpenID/channel ID")
        msg_id = event.get("msg_id") or event.get("message_id") or (event.get("official") or {}).get("d", {}).get("id")
        if isinstance(content, str):
            payload: dict[str, Any] = {"content": content, "msg_type": 0}
        elif isinstance(content, dict):
            payload = dict(content)
        else:
            payload = {"content": str(content), "msg_type": 0}
        if msg_id and "msg_id" not in payload:
            payload["msg_id"] = msg_id
        if msg_id and "msg_seq" not in payload and scope in ("group", "c2c"):
            payload["msg_seq"] = tracker.next_seq(str(msg_id))
        params: dict[str, Any] = {"scope": scope, "target": target, "payload": payload}
        self_id = event.get("self_id")
        if isinstance(self_id, int) and not isinstance(self_id, bool) and self_id > 0:
            params["self_id"] = self_id
        elif isinstance(event.get("app_id"), str) and event["app_id"]:
            params["app_id"] = event["app_id"]
        if isinstance(event.get("protocol_id"), int):
            params["protocol_id"] = event["protocol_id"]
        return "ob_send_message", params

    if isinstance(content, str):
        segments: list[dict[str, Any]] = [{"type": "text", "data": {"text": content}}]
    elif isinstance(content, list):
        segments = content
    elif isinstance(content, dict):
        segments = [content]
    else:
        segments = [{"type": "text", "data": {"text": str(content)}}]

    post_type = event.get("post_type")
    if post_type == "group_message":
        return "send_group_msg", {
            "self_id": event["self_id"],
            "protocol_id": event["protocol_id"],
            "group_id": event["group_id"],
            "message": segments,
        }
    if post_type == "group_temp_message":
        sender = event.get("sender") or {}
        return "send_group_temp_msg", {
            "self_id": event["self_id"],
            "protocol_id": event["protocol_id"],
            "group_id": event["group_id"],
            "user_id": sender.get("user_id", event.get("user_id")),
            "message": segments,
        }
    if post_type == "friend_message":
        sender = event.get("sender") or {}
        return "send_private_msg", {
            "self_id": event["self_id"],
            "protocol_id": event["protocol_id"],
            "user_id": sender.get("user_id", event.get("user_id")),
            "message": segments,
        }
    raise TypeError(f"Unsupported event post_type for reply(): {post_type}")


class EventBus:
    def __init__(self) -> None:
        self._listeners: dict[str, list[Callable[..., Any]]] = {}

    def on(self, name: str, handler: Callable[..., Any] | None = None):
        def decorator(fn: Callable[..., Any]) -> Callable[..., Any]:
            self._listeners.setdefault(name, []).append(fn)
            return fn

        if handler is not None:
            return decorator(handler)
        return decorator

    def off(self, name: str, handler: Callable[..., Any]) -> None:
        items = self._listeners.get(name)
        if items and handler in items:
            items.remove(handler)

    def dispatch(self, name: str, *args: Any) -> None:
        for fn in list(self._listeners.get(name, [])):
            try:
                res = fn(*args)
                if inspect.isawaitable(res):
                    try:
                        loop = asyncio.get_running_loop()
                        loop.create_task(self._safe_await(res))
                    except RuntimeError:
                        pass
            except Exception:
                pass

    @staticmethod
    async def _safe_await(coro: Any) -> None:
        try:
            await coro
        except Exception:
            pass
