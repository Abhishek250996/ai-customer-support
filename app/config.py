from dotenv import load_dotenv
from pydantic_settings import BaseSettings

load_dotenv()


class Settings(BaseSettings):
    google_client_id: str
    google_client_secret: str
    google_refresh_token: str
    google_api_key: str
    database_url: str
    classifier_model: str = "google:gemini-3.5-flash-lite"
    agent_model: str = "google:gemini-3.8-flash"
    # Tried in order when the main model is busy (503) or down. Comma-separated.
    fallback_models: str = "google:gemini-3.5-flash-lite,google:gemini-3.1-flash-lite"
    model_timeout_seconds: int = 60

    def with_fallbacks(self, model: str) -> list[str]:
        return [model] + [m.strip() for m in self.fallback_models.split(",") if m.strip() != model]
    poll_interval_seconds: int = 60
    dashboard_username: str = "admin"
    dashboard_password: str = ""


settings = Settings()