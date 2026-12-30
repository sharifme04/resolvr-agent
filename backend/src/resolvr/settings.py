"""Configuration, read from the environment or from `backend/.env`."""

from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict

_ENVIRONMENT = SettingsConfigDict(env_prefix="RESOLVR_", env_file=".env", extra="ignore")


class Settings(BaseSettings):
    """What the running app needs."""

    model_config = _ENVIRONMENT

    database_url: SecretStr
    web_origin: str
    """Where the web app is served from. Changes from any other origin are refused."""
    is_cookie_secure: bool = True
    """Off only for local work, where there is no HTTPS."""
    is_worker_enabled: bool = True
    """Off in tests that run background jobs themselves."""


class MigrationSettings(BaseSettings):
    """What migrations need. Kept apart so the app never holds the owner's password."""

    model_config = _ENVIRONMENT

    owner_database_url: SecretStr
