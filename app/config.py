from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    internal_api_key: str
    shopify_api_version: str = "2026-10"
    database_url: str = "sqlite:///./relay.db"
    dev_shop_domain: str | None = None
    dev_shop_access_token: str | None = None

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")


settings = Settings()
