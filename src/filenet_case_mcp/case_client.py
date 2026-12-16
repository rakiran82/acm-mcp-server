from .client import (
    CaseClientError,
    _RestClient,
    _domain,
    _require_configuration,
    _tls_setting,
)
from .config import Settings, get_config_value


class CaseClient(_RestClient):
    error_type = CaseClientError
    api_path = "/CaseManager/CASEREST/v1"

    def __init__(self, settings: Settings, environment: str):
        domain = _domain(environment)
        default_domain = environment == settings.default_domain
        base_url = (
            get_config_value(domain.case_base_url_env)
            or (get_config_value("CASE_BASE_URL") if default_domain else None)
            or (settings.case_base_url if default_domain else None)
        )
        username = (
            get_config_value(domain.case_username_env)
            or (get_config_value("CASE_USER") if default_domain else None)
            or (settings.case_user if default_domain else None)
        )
        password = (
            get_config_value(domain.case_password_env)
            or (get_config_value("CASE_PASS") if default_domain else None)
            or (settings.case_pass if default_domain else None)
        )
        _require_configuration(environment, "CASEREST", base_url, username, password)
        self.origin_url = base_url.rstrip("/")
        super().__init__(
            self.origin_url + self.api_path,
            username,
            password,
            _tls_setting(environment, "CASE_VERIFY_TLS", settings.case_verify_tls),
        )
        self.environment = environment
