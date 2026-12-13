"""Configuration classes for the Leave Management REST API."""

import os
from datetime import timedelta
from urllib.parse import urlsplit, urlunsplit
from sqlalchemy.pool import StaticPool


BASE_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))


def sanitize_db_uri(uri: str) -> str:
    """Mask password credentials in a database URI before logging."""
    if not uri or uri.startswith("sqlite:"):
        return uri
    parts = urlsplit(uri)
    if parts.password:
        host = parts.hostname or ""
        port = f":{parts.port}" if parts.port else ""
        user = parts.username or ""
        netloc = f"{user}:***@{host}{port}"
        return urlunsplit((parts.scheme, netloc, parts.path, parts.query, parts.fragment))
    return uri


class BaseConfig:
    """Shared default configuration."""

    SECRET_KEY = os.environ.get("SECRET_KEY", "dev-only-api-secret-key-at-least-32-chars")
    JWT_SECRET_KEY = os.environ.get(
        "JWT_SECRET_KEY", "dev-only-jwt-secret-key-at-least-32-chars"
    )
    JWT_ACCESS_TOKEN_EXPIRES = timedelta(
        seconds=int(os.environ.get("JWT_ACCESS_TOKEN_EXPIRES_SECONDS", "3600"))
    )
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    CACHE_TYPE = os.environ.get("CACHE_TYPE", "SimpleCache")
    CACHE_DEFAULT_TIMEOUT = int(os.environ.get("CACHE_DEFAULT_TIMEOUT", "60"))
    LOG_LEVEL = os.environ.get("LOG_LEVEL", "INFO")
    CORS_ORIGINS = [
        origin.strip()
        for origin in os.environ.get(
            "CORS_ORIGINS", "http://127.0.0.1:5000,http://localhost:5000"
        ).split(",")
        if origin.strip()
    ]


class DevelopmentConfig(BaseConfig):
    """Local development configuration using SQLite."""

    DEBUG = True
    SQLALCHEMY_DATABASE_URI = os.environ.get(
        "DATABASE_URL",
        f"sqlite:///{os.path.join(BASE_DIR, 'instance', 'leave_management.db')}",
    )


class TestingConfig(BaseConfig):
    """Isolated testing configuration using an in-memory SQLite database."""

    TESTING = True
    DEBUG = False
    SECRET_KEY = "test-api-secret-key-at-least-32-bytes-long"
    JWT_SECRET_KEY = "test-jwt-secret-key-at-least-32-bytes-long"
    JWT_ACCESS_TOKEN_EXPIRES = timedelta(minutes=30)
    SQLALCHEMY_DATABASE_URI = "sqlite:///:memory:"
    SQLALCHEMY_ENGINE_OPTIONS = {
        "connect_args": {"check_same_thread": False},
        "poolclass": StaticPool,
    }
    CACHE_TYPE = "SimpleCache"
    CACHE_DEFAULT_TIMEOUT = 60
    LOG_LEVEL = "INFO"


class ProductionConfig(BaseConfig):
    """Production configuration requiring explicit environment secrets."""

    DEBUG = False
    SQLALCHEMY_DATABASE_URI = os.environ.get("DATABASE_URL", "")
    CACHE_TYPE = os.environ.get("CACHE_TYPE", "RedisCache")


CONFIG_MAP = {
    "development": DevelopmentConfig,
    "testing": TestingConfig,
    "production": ProductionConfig,
}
