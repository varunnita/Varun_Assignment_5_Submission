"""Configuration classes for the Flask Client Application."""

import os
from datetime import timedelta


class BaseConfig:
    """Shared client configuration."""

    SECRET_KEY = os.environ.get(
        "SECRET_KEY", "dev-only-client-secret-key-at-least-32-chars"
    )
    API_BASE_URL = os.environ.get("API_BASE_URL", "http://127.0.0.1:5001").rstrip("/")
    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = os.environ.get("SESSION_COOKIE_SAMESITE", "Lax")
    SESSION_COOKIE_SECURE = (
        os.environ.get("SESSION_COOKIE_SECURE", "false").lower() == "true"
    )
    PERMANENT_SESSION_LIFETIME = timedelta(
        seconds=int(os.environ.get("SESSION_LIFETIME_SECONDS", "3600"))
    )
    WTF_CSRF_ENABLED = True
    WTF_CSRF_HEADERS = ["X-CSRFToken", "X-CSRF-Token"]
    LOG_LEVEL = os.environ.get("LOG_LEVEL", "INFO")


class DevelopmentConfig(BaseConfig):
    """Local development client configuration."""

    DEBUG = True


class TestingConfig(BaseConfig):
    """Isolated testing client configuration."""

    TESTING = True
    DEBUG = False
    SECRET_KEY = "test-client-secret-key-at-least-32-bytes-long"
    API_BASE_URL = "http://api.test"
    SESSION_COOKIE_SECURE = False
    WTF_CSRF_ENABLED = True


class ProductionConfig(BaseConfig):
    """Production client configuration."""

    DEBUG = False
    SESSION_COOKIE_SECURE = True


CONFIG_MAP = {
    "development": DevelopmentConfig,
    "testing": TestingConfig,
    "production": ProductionConfig,
}
