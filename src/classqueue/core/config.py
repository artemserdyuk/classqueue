from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_prefix="CLASSQUEUE_",
        env_file=".env",
        extra="ignore",
    )

    database_url: SecretStr
