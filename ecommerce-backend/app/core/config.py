"""
Centralized application configuration.

All environment-dependent values are read ONCE here and reused everywhere
else in the app. This avoids scattering os.getenv() calls across the
codebase and makes the app safe to deploy across dev/staging/production
just by changing the .env file.
"""

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    # App
    APP_NAME: str = "E-Commerce Backend API"
    APP_ENV: str = "development"
    DEBUG: bool = True

    # Database
    DATABASE_URL: str

    # JWT / Security
    SECRET_KEY: str
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60

    # CORS — comma-separated list of allowed origins, e.g.
    # "https://myshop.com,https://admin.myshop.com". Defaults to "*" for
    # local development only; set explicit origins in production.
    CORS_ORIGINS: str = "*"

    # Product image uploads
    UPLOAD_DIR: str = "uploads/products"
    MAX_IMAGE_SIZE_MB: int = 5

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=True,
        extra="ignore",
    )

    @property
    def cors_origins_list(self) -> list[str]:
        if self.CORS_ORIGINS.strip() == "*":
            return ["*"]
        return [origin.strip() for origin in self.CORS_ORIGINS.split(",") if origin.strip()]


settings = Settings()

# ---------------------------------------------------------------------
# Production safety check: refuse to boot with an insecure default
# SECRET_KEY when APP_ENV=production. This prevents accidentally
# deploying with a guessable JWT signing key.
# ---------------------------------------------------------------------
_INSECURE_DEFAULTS = {"", "change-this-to-a-long-random-secret-key", "secret", "changeme"}
if settings.APP_ENV.lower() == "production" and (
    settings.SECRET_KEY.strip().lower() in _INSECURE_DEFAULTS or len(settings.SECRET_KEY) < 32
):
    raise RuntimeError(
        "Refusing to start in production with a missing/weak SECRET_KEY. "
        "Set a strong, random SECRET_KEY (32+ characters) in your .env file."
    )

