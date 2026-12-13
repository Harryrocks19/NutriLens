from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    database_url: str
    secret_key: str
    algorithm: str = "HS256"
    access_token_expire_minutes: int = 60
    refresh_token_expire_days: int = 30

    ollama_base_url: str = "http://localhost:11434"
    ollama_model: str = "llama3.2:3b"

    tesseract_cmd: str = "tesseract"

    debug: bool = False
    # Stored as comma-separated string; use .allowed_origins_list for a list
    allowed_origins: str = "http://localhost,http://10.0.2.2"

    @property
    def allowed_origins_list(self) -> list[str]:
        return [o.strip() for o in self.allowed_origins.split(",") if o.strip()]


settings = Settings()
