from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=(".env", "../.env"), extra="ignore")

    app_env: str = "development"
    database_url: str = "postgresql+psycopg://postgres:change_me@localhost:5432/what_can_i_do"
    direct_database_url: str = ""
    cors_origins: str = "http://localhost:5173,https://markyourmoments.vercel.app"
    provider_api_keys: str = ""
    google_maps_api_key: str = ""
    google_maps_api_keys: str = ""
    openrouter_api_key: str = ""
    openrouter_api_keys: str = ""
    llm_provider: str = "openrouter"
    llm_model: str = ""
    llm_timeout_seconds: float = 60.0
    conversation_retention_days: int = 30

    @property
    def cors_origin_list(self) -> list[str]:
        return [origin.strip().rstrip("/") for origin in self.cors_origins.split(",") if origin.strip()]


settings = Settings()
