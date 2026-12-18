from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    database_url: str
    secret_key: str
    algorithm: str = "HS256"
    access_token_expire_minutes: int = 60
    refresh_token_expire_days: int = 30

    ollama_base_url: str = ""
    ollama_model: str = "llama3.2:3b"

    tesseract_cmd: str = "tesseract"

    # Supabase configuration (server-side only)
    # SUPABASE_SERVICE_ROLE_KEY is the primary key for SDK v2.8.0 compatibility.
    # SUPABASE_SECRET_KEY is documented for future SDK upgrades (v2.34.3+).
    supabase_url: str = ""
    supabase_service_role_key: str = ""
    supabase_secret_key: str = ""

    debug: bool = False
    # Stored as comma-separated string; use .allowed_origins_list for a list
    allowed_origins: str = ""

    @property
    def allowed_origins_list(self) -> list[str]:
        return [o.strip() for o in self.allowed_origins.split(",") if o.strip()]

    @property
    def ollama_enabled(self) -> bool:
        """Ollama is disabled by default in production. Enable only when URL is set."""
        return bool(self.ollama_base_url.strip())

    @property
    def supabase_api_key(self) -> str:
        """Return the Supabase API key for client initialization.

        SUPABASE_SERVICE_ROLE_KEY is the primary key (JWT format, compatible
        with supabase-py v2.8.0). SUPABASE_SECRET_KEY is documented for future
        SDK upgrades but is NOT compatible with v2.8.0 due to JWT regex
        validation in the client constructor.
        """
        return self.supabase_service_role_key.strip() or self.supabase_secret_key.strip()

    @property
    def supabase_configured(self) -> bool:
        """Supabase Storage is configured when URL and an API key are set."""
        return bool(self.supabase_url.strip() and self.supabase_api_key.strip())


settings = Settings()
