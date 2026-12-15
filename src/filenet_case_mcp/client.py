import os
from urllib.parse import quote

import httpx

from .config import Settings


class CaseClientError(RuntimeError):
    pass


class CaseClient:
    def __init__(self, settings: Settings, environment: str):
        self.settings = settings
        self.environment = environment
        host = os.getenv(f"{environment.upper()}_CASE_BASE_URL")
        user_env = f"{environment.upper()}_CASE_USER"
        pass_env = f"{environment.upper()}_CASE_PASS"
        host = host or os.getenv("CASE_BASE_URL") or settings.case_base_url
        username = os.getenv(user_env) or os.getenv("CASE_USER") or settings.case_user
        password = os.getenv(pass_env) or os.getenv("CASE_PASS") or settings.case_pass

        if not host:
            raise CaseClientError(
                f"No base URL configured for environment '{environment}'. "
                f"Set {environment.upper()}_CASE_BASE_URL."
            )
        if not username or not password:
            raise CaseClientError(
                f"No credentials configured for environment '{environment}'. "
                f"Set {environment.upper()}_CASE_USER and {environment.upper()}_CASE_PASS."
            )

        self.base_url = host.rstrip("/") + "/CaseManager/CASEREST/v1"
        self.auth = (username, password)
        verify = os.getenv(f"{environment.upper()}_CASE_VERIFY_TLS")
        self.verify = (
            verify.lower() not in {"0", "false", "no"}
            if verify is not None
            else settings.case_verify_tls
        )

    async def get(self, path: str, params: dict | None = None) -> dict:
        async with httpx.AsyncClient(
            auth=self.auth, verify=self.verify, timeout=30.0
        ) as client:
            response = await client.get(f"{self.base_url}/{path.lstrip('/')}", params=params)
            if response.is_error:
                raise CaseClientError(
                    f"{response.status_code} {response.reason_phrase}: "
                    f"{response.text[:500]}"
                )
            return response.json()

    async def post(self, path: str, payload: dict) -> dict:
        async with httpx.AsyncClient(
            auth=self.auth, verify=self.verify, timeout=30.0
        ) as client:
            response = await client.post(
                f"{self.base_url}/{path.lstrip('/')}", json=payload
            )
            if response.is_error:
                raise CaseClientError(
                    f"{response.status_code} {response.reason_phrase}: "
                    f"{response.text[:500]}"
                )
            return response.json()


def case_id(value: str) -> str:
    return quote(value, safe="")
