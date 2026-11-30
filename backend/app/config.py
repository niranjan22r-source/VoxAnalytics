from pathlib import Path
from pydantic_settings import BaseSettings, SettingsConfigDict


BASE_DIR = Path(__file__).resolve().parents[1]


class Settings(BaseSettings):
    app_name: str = "VoxAnalytics"
    app_version: str = "1.0.0"
    environment: str = "development"

    backend_host: str = "0.0.0.0"
    backend_port: int = 8000

    database_url: str = f"sqlite:///{(BASE_DIR / 'data' / 'voxanalytics.db').as_posix()}"
    upload_dir: str = str(BASE_DIR / "uploads")
    data_dir: str = str(BASE_DIR / "data")
    max_upload_mb: int = 20

    cors_origins: str = "http://localhost:5173,http://localhost:3000,http://127.0.0.1:5173,http://127.0.0.1:3000"

    ai_provider: str = "openai-compatible"
    ai_api_key: str = ""
    ai_base_url: str = "https://integrate.api.nvidia.com/v1"
    ai_model: str = "meta/llama-3.1-70b-instruct"
    ai_timeout_seconds: int = 30

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]

    @property
    def max_upload_bytes(self) -> int:
        return self.max_upload_mb * 1024 * 1024


settings = Settings()

# Ensure runtime directories exist
Path(settings.data_dir).mkdir(parents=True, exist_ok=True)
Path(settings.upload_dir).mkdir(parents=True, exist_ok=True)
