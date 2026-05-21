"""
Minimal MiMo client — OpenAI-compatible chat completions only.
Sync, no streaming, no function calling. Tiny dependency surface.
"""

from __future__ import annotations

import json
import os
from dataclasses import dataclass
from typing import Any

import httpx


DEFAULT_BASE_URL = "https://api.xiaomimimo.com/v1"
DEFAULT_MODEL = "mimo-v2.5-pro"
DEFAULT_TIMEOUT = 60.0


class MiMoError(RuntimeError):
    """Raised when the MiMo API returns a non-2xx response or times out."""


@dataclass(frozen=True)
class MiMoResponse:
    content: str
    prompt_tokens: int
    completion_tokens: int
    total_tokens: int
    model: str
    raw: dict[str, Any]


class MiMoClient:
    def __init__(
        self,
        api_key: str,
        base_url: str = DEFAULT_BASE_URL,
        model: str = DEFAULT_MODEL,
        timeout: float = DEFAULT_TIMEOUT,
    ) -> None:
        if not api_key:
            raise MiMoError(
                "MIMO_API_KEY is empty. Get one at https://platform.xiaomimimo.com/ "
                "and put it in .env as MIMO_API_KEY=..."
            )
        self.api_key = api_key
        self.base_url = base_url.rstrip("/")
        self.model = model
        self.timeout = timeout

    @classmethod
    def from_env(cls) -> "MiMoClient":
        return cls(
            api_key=os.environ.get("MIMO_API_KEY", ""),
            base_url=os.environ.get("MIMO_API_URL", DEFAULT_BASE_URL),
            model=os.environ.get("MIMO_MODEL", DEFAULT_MODEL),
        )

    def complete(
        self,
        system: str,
        user: str,
        *,
        temperature: float = 0.2,
        max_tokens: int = 1024,
        response_format: str | None = None,
    ) -> MiMoResponse:
        url = f"{self.base_url}/chat/completions"
        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
        }
        body: dict[str, Any] = {
            "model": self.model,
            "messages": [
                {"role": "system", "content": system},
                {"role": "user", "content": user},
            ],
            "temperature": temperature,
            "max_tokens": max_tokens,
        }
        if response_format == "json_object":
            body["response_format"] = {"type": "json_object"}

        try:
            with httpx.Client(timeout=self.timeout) as http:
                r = http.post(url, headers=headers, json=body)
        except httpx.TimeoutException as exc:
            raise MiMoError(f"MiMo request timed out after {self.timeout}s") from exc
        except httpx.RequestError as exc:
            raise MiMoError(f"MiMo request failed: {exc}") from exc

        if r.status_code >= 400:
            raise MiMoError(f"MiMo API returned HTTP {r.status_code}: {r.text[:500]}")

        data = r.json()
        try:
            choice = data["choices"][0]["message"]["content"]
            usage = data.get("usage", {})
        except (KeyError, IndexError) as exc:
            raise MiMoError(f"Unexpected MiMo response shape: {json.dumps(data)[:500]}") from exc

        return MiMoResponse(
            content=choice,
            prompt_tokens=usage.get("prompt_tokens", 0),
            completion_tokens=usage.get("completion_tokens", 0),
            total_tokens=usage.get("total_tokens", 0),
            model=data.get("model", self.model),
            raw=data,
        )
