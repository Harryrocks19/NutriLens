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


settings = Settings()
