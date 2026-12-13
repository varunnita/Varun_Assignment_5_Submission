"""Application factory for the Employee Leave Management REST API."""

import logging
import os
from flask import Flask, jsonify
from werkzeug.exceptions import HTTPException

from .config import CONFIG_MAP, sanitize_db_uri
from .extensions import cache, cors, db, jwt, migrate
from .logging_config import configure_logging
from .routes.auth import auth_bp
from .routes.employees import employees_bp
from .routes.leaves import leaves_bp
from .seed import seed_initial_data
from .utils.exceptions import ApiError


def create_app(config_name: str | None = None) -> Flask:
    """Create and configure the Flask REST API application instance."""
    env_name = (config_name or os.environ.get("FLASK_ENV", "development")).lower()
    config_cls = CONFIG_MAP.get(env_name, CONFIG_MAP["development"])

    app = Flask(__name__, instance_relative_config=True)
    app.config.from_object(config_cls)

    if not app.config.get("TESTING", False):
        os.makedirs(app.instance_path, exist_ok=True)

    configure_logging(app)
    logger = logging.getLogger("api_app")

    db.init_app(app)
    migrate.init_app(app, db)
    jwt.init_app(app)
    cache.init_app(app)
    cors.init_app(
        app,
        resources={r"/api/*": {"origins": app.config["CORS_ORIGINS"]}},
        supports_credentials=False,
    )

    # Register blueprints
    app.register_blueprint(auth_bp)
    app.register_blueprint(leaves_bp)
    app.register_blueprint(employees_bp)

    @app.get("/api/health")
    def health():
        return jsonify({"status": "ok", "service": "leave-management-api"}), 200

    _register_jwt_handlers(logger)
    _register_error_handlers(app, logger)
    _register_cli_commands(app)

    logger.info(
        "API application initialized: env=%s cache=%s db=%s",
        env_name,
        app.config.get("CACHE_TYPE"),
        sanitize_db_uri(app.config.get("SQLALCHEMY_DATABASE_URI", "")),
    )
    return app


def _register_jwt_handlers(logger: logging.Logger) -> None:
    """Return consistent JSON 401 responses for missing/invalid/expired tokens."""

    @jwt.expired_token_loader
    def expired_token(_jwt_header, _jwt_payload):
        logger.warning("JWT rejected: reason=expired_token")
        return jsonify({"error": "Token has expired. Please log in again."}), 401

    @jwt.invalid_token_loader
    def invalid_token(_reason):
        logger.warning("JWT rejected: reason=invalid_token")
        return jsonify({"error": "Invalid authentication token."}), 401

    @jwt.unauthorized_loader
    def missing_token(_reason):
        logger.warning("JWT rejected: reason=missing_token")
        return jsonify({"error": "Authentication token is required."}), 401

    @jwt.revoked_token_loader
    def revoked_token(_jwt_header, _jwt_payload):
        logger.warning("JWT rejected: reason=revoked_token")
        return jsonify({"error": "Authentication token has been revoked."}), 401


def _register_error_handlers(app: Flask, logger: logging.Logger) -> None:
    """Register safe JSON error handlers without leaking stack traces."""

    @app.errorhandler(ApiError)
    def handle_api_error(exc: ApiError):
        return jsonify({"error": exc.message}), exc.status_code

    @app.errorhandler(HTTPException)
    def handle_http_exception(exc: HTTPException):
        return jsonify({"error": exc.description}), exc.code or 500

    @app.errorhandler(Exception)
    def handle_unexpected_error(exc: Exception):
        logger.exception("Unhandled exception in API: %s", type(exc).__name__)
        return jsonify({"error": "An unexpected internal server error occurred."}), 500


def _register_cli_commands(app: Flask) -> None:
    """Register Flask CLI commands for database initialization and seeding."""

    @app.cli.command("init-db")
    def init_db_command():
        """Create all database tables."""
        db.create_all()
        print("Database tables created.")

    @app.cli.command("seed-db")
    def seed_db_command():
        """Seed initial Admin and demo Employee records."""
        db.create_all()
        result = seed_initial_data()
        print(f"Seed complete: {result}")
