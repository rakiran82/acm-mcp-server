import os
from typing import Any
from urllib.parse import quote

import httpx

from .config import DOMAINS, Settings, get_config_value


class ACMClientError(RuntimeError):
    pass


class CaseClientError(ACMClientError):
    pass


class ProcessEngineClientError(ACMClientError):
    pass


class _RestClient:
    error_type = ACMClientError

    def __init__(
        self,
        base_url: str,
        username: str,
        password: str,
        verify_tls: bool,
    ):
        self.base_url = base_url.rstrip("/")
        self.auth = (username, password)
        self.verify_tls = verify_tls

    async def request(
        self,
        method: str,
        path: str,
        params: dict | None = None,
        payload: dict | None = None,
        headers: dict[str, str] | None = None,
        absolute_url: str | None = None,
    ) -> tuple[Any, dict[str, str]]:
        async with httpx.AsyncClient(
            auth=self.auth,
            verify=self.verify_tls,
            timeout=30.0,
        ) as client:
            response = await client.request(
                method,
                absolute_url or f"{self.base_url}/{path.lstrip('/')}",
                params=params,
                json=payload,
                headers=headers,
            )
        if response.is_error:
            raise self.error_type(
                f"{response.status_code} {response.reason_phrase}: "
                f"{response.text[:500]}"
            )
        if response.status_code == 204 or not response.content:
            data = {}
        else:
            data = response.json()
        return data, dict(response.headers)

    async def get(self, path: str, params: dict | None = None) -> Any:
        data, _ = await self.request("GET", path, params=params)
        return data

    async def get_url(self, url: str, params: dict | None = None) -> Any:
        data, _ = await self.request("GET", "", params=params, absolute_url=url)
        return data

    async def write(
        self,
        method: str,
        path: str,
        payload: dict | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        data, _ = await self.request(
            method, path, payload=payload, headers=headers
        )
        return data

    async def get_with_etag(
        self, path: str, params: dict | None = None
    ) -> tuple[Any, str | None]:
        data, headers = await self.request("GET", path, params=params)
        return data, headers.get("etag") or headers.get("ETag")


def _domain(environment: str):
    key = environment.strip().lower()
    try:
        return DOMAINS[key]
    except KeyError as exc:
        raise ACMClientError(
            f"Unknown environment {environment!r}; choose one of {', '.join(DOMAINS)}"
        ) from exc


def _require_configuration(environment: str, service: str, base_url, username, password):
    missing = []
    if not base_url:
        missing.append("base URL")
    if not username:
        missing.append("username")
    if not password:
        missing.append("password")
    if missing:
        raise ACMClientError(
            f"{service} is not configured for domain {environment!r}: "
            f"missing {', '.join(missing)}"
        )


def _tls_setting(environment: str, name: str, default: bool) -> bool:
    value = get_config_value(f"{environment.upper()}_{name}") or get_config_value(name)
    if value is None:
        return default
    return value.strip().lower() not in {"0", "false", "no", "off"}


def case_id(value: str) -> str:
    return quote(value, safe="")
