from functools import lru_cache
from typing import Optional

from pydantic import BaseModel, Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class DomainConfig(BaseModel):
    host: str
    username_env: str
    password_env: str
    verify_tls: bool = True


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    mcp_host: str = "127.0.0.1"
    mcp_port: int = 8080
    default_domain: str = "filenet"
    case_base_url: Optional[str] = None
    case_user: Optional[str] = None
    case_pass: Optional[str] = None
    case_verify_tls: bool = True
    case_base_url_env: Optional[str] = Field(default=None, exclude=True)
    case_username_env: Optional[str] = Field(default=None, exclude=True)
    case_password_env: Optional[str] = Field(default=None, exclude=True)
