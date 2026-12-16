import json
import os
from functools import lru_cache
from typing import Optional

from dotenv import dotenv_values
from pydantic import BaseModel, Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class DomainConfig(BaseModel):
    case_base_url_env: str
    pe_base_url_env: str
    case_username_env: str
    case_password_env: str
    pe_username_env: str
    pe_password_env: str


DOMAINS = {
    key: DomainConfig(
        case_base_url_env=f"CASE_BASE_URL_{key.upper()}",
        pe_base_url_env=f"PE_BASE_URL_{key.upper()}",
        case_username_env=f"CASEREST_USER_{key.upper()}",
        case_password_env=f"CASEREST_PASS_{key.upper()}",
        pe_username_env=f"P8BPMREST_USER_{key.upper()}",
        pe_password_env=f"P8BPMREST_PASS_{key.upper()}",
    )
    for key in ("col", "ops", "bko", "cms")
}

SOLUTION_DOMAIN_DEFAULTS = {
    "Lossmit": "col",
    "Complients Tracking": "bko",
    "CLC": "bko",
    "BSG": "bko",
    "LHB": "bko",
    "ECHO": "ops",
    "BECS": "col",
    "FSI": "col",
    "RS": "bko",
    "CBD": "ops",
    "Cosmos": "col",
    "Fraud Lost and Stolen": "col",
    "WIA": "ops",
    "IDPN": "col",
    "Tacops": "col",
    "CCPA": "col",
    "Promo": "col",
    "SCRA": "ops",
    "Auto Network": "bko",
    "Amazon Secure card": "bko",
    "RMM": "bko",
    "EHD & MS": "ops",
    "CGUI": "ops",
    "WWR/DMF": "ops",
    "WWR": "ops",
    "CMS": "bko",
    "DID": "bko",
    "CONSUMER BANKING": "col",
}


def get_config_value(name: str) -> Optional[str]:
    return os.getenv(name) or dotenv_values(".env").get(name)


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    mcp_host: str = "127.0.0.1"
    mcp_port: int = 8080
    default_domain: str = "cms"
    case_verify_tls: bool = True
    pe_verify_tls: bool = True
    case_base_url: Optional[str] = None
    case_user: Optional[str] = None
    case_pass: Optional[str] = None
    pe_base_url: Optional[str] = None
    pe_user: Optional[str] = None
    pe_pass: Optional[str] = None
    acm_solutions_by_domain: Optional[str] = Field(default=None, exclude=True)

    def solutions_by_domain(self) -> dict[str, str]:
        raw = self.acm_solutions_by_domain or get_config_value("ACM_SOLUTIONS_BY_DOMAIN") or "{}"
        try:
            solutions = json.loads(raw)
        except json.JSONDecodeError as exc:
            raise ValueError("ACM_SOLUTIONS_BY_DOMAIN must be valid JSON") from exc
        if not isinstance(solutions, dict):
            raise ValueError("ACM_SOLUTIONS_BY_DOMAIN must be a JSON object")
        normalized = {
            solution.strip().casefold(): domain
            for solution, domain in SOLUTION_DOMAIN_DEFAULTS.items()
        }
        for solution, domain in solutions.items():
            if not isinstance(solution, str) or not solution.strip():
                raise ValueError("Solution names must be non-empty strings")
            if not isinstance(domain, str) or domain.lower() not in DOMAINS:
                raise ValueError(f"Unknown domain configured for solution {solution!r}")
            normalized[solution.strip().casefold()] = domain.lower()
        return normalized


@lru_cache
def get_settings() -> Settings:
    return Settings()


SOLUTIONS_BY_DOMAIN = get_settings().solutions_by_domain()
