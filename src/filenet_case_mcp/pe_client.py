from .client import (
    ProcessEngineClientError,
    _RestClient,
    _domain,
    _require_configuration,
    _tls_setting,
)
from .config import Settings, get_config_value


class ProcessEngineClient(_RestClient):
    error_type = ProcessEngineClientError

    def __init__(self, settings: Settings, environment: str):
        domain = _domain(environment)
        default_domain = environment == settings.default_domain
        base_url = (
            get_config_value(domain.pe_base_url_env)
            or (get_config_value("PE_BASE_URL") if default_domain else None)
            or (settings.pe_base_url if default_domain else None)
        )
        username = (
            get_config_value(domain.pe_username_env)
            or (get_config_value("P8BPMREST_USER") if default_domain else None)
            or (settings.pe_user if default_domain else None)
        )
        password = (
            get_config_value(domain.pe_password_env)
            or (get_config_value("P8BPMREST_PASS") if default_domain else None)
            or (settings.pe_pass if default_domain else None)
        )
        _require_configuration(environment, "P8BPMREST", base_url, username, password)
        super().__init__(
            base_url,
            username,
            password,
            _tls_setting(environment, "PE_VERIFY_TLS", settings.pe_verify_tls),
        )
        self.environment = environment
