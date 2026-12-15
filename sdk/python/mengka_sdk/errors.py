from __future__ import annotations

from typing import Any


class SDKError(Exception):
    """Unified error raised by Mengka-NT SDK transports and action results."""

    def __init__(
        self,
        message: str,
        *,
        code: str | int | None = None,
        action: str | None = None,
        status: str | None = None,
        response: dict[str, Any] | None = None,
        official_response: dict[str, Any] | None = None,
        required_level: int | None = None,
        current_level: int | None = None,
        err_code: int | None = None,
        uncertain: bool = False,
        http_status: int | None = None,
    ) -> None:
        super().__init__(message)
        self.code = code
        self.action = action
        self.status = status
        self.response = response
        self.official_response = official_response
        self.required_level = required_level
        self.current_level = current_level
        self.err_code = err_code
        self.uncertain = uncertain
        self.http_status = http_status
