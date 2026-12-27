from zoneinfo import ZoneInfo

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Reads values from environment variables / the .env file.

    Field names map to env vars case-insensitively: DATABASE_URL -> database_url.
    If a required value is missing, the app fails at startup with a clear error.
    """

    database_url: str
    secret_key: str
    # A login lasts 15 days from the LAST visit: the app swaps in a fresh token every time it is opened (/auth/refresh).
    access_token_expire_minutes: int = 60 * 24 * 15
    algorithm: str = "HS256"
    # Frontend addresses allowed to call this API from a browser (comma-separated in .env).
    # LLM used to read syllabi. Leave the key empty to disable AI features (everything else still works).
    openrouter_api_key: str = ""
    openrouter_model: str = "prime-intellect/intellect-4:free"   # pinned: "openrouter/free" picks a RANDOM free model
    # Comma-separated; tried in order if the model above is busy or rate-limited.
    openrouter_fallback_models: str = "z-ai/glm-5.3:free,openrouter/free"
    openrouter_base_url: str = "https://openrouter.ai/api/v1"
    llm_timeout_seconds: int = 90
    # OpenRouter's free tier allows ~50 requests a day for the whole key, so we share it out.
    # Every real request to the AI counts (a retry after a bad answer counts too).
    ai_requests_per_user_per_day: int = 10
    ai_requests_per_day_total: int = 45
    # Optional: a free YouTube Data API key turns on in-app video suggestions. Without it we link to a YouTube search.
    youtube_api_key: str = ""
    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173"

    model_config = SettingsConfigDict(env_file=".env")


settings = Settings()

# The app is built for students in India, so "today", streaks and study slots
# are all calculated in Indian Standard Time. Import this wherever a local date is needed.
APP_TZ = ZoneInfo("Asia/Kolkata")
