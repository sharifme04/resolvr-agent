"""Configuration, read from the environment or from `backend/.env`."""

from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict

_ENVIRONMENT = SettingsConfigDict(env_prefix="RESOLVR_", env_file=".env", extra="ignore")


class Settings(BaseSettings):
    """What the running app needs."""

    model_config = _ENVIRONMENT

    database_url: SecretStr


class MigrationSettings(BaseSettings):
    """What migrations need. Kept apart so the app never holds the owner's password."""

    model_config = _ENVIRONMENT

    owner_database_url: SecretStr
