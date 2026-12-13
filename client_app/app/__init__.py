"""Application factory for the Employee Leave Management Flask Client."""

import logging
import os
from flask import Flask, jsonify, render_template, request, url_for
from flask_wtf.csrf import CSRFError, CSRFProtect

from .config import CONFIG_MAP
from .logging_config import configure_logging
from .routes.api_proxy import api_proxy_bp
from .routes.auth import auth_bp
from .routes.pages import pages_bp

csrf = CSRFProtect()


def create_app(config_name: str | None = None) -> Flask:
    """Create and configure the Flask Client application instance."""
    env_name = (config_name or os.environ.get("FLASK_ENV", "development")).lower()
    config_cls = CONFIG_MAP.get(env_name, CONFIG_MAP["development"])

    app = Flask(__name__)
    app.config.from_object(config_cls)

    configure_logging(app)
    logger = logging.getLogger("client_app")

    csrf.init_app(app)

    app.register_blueprint(auth_bp)
    app.register_blueprint(pages_bp)
    app.register_blueprint(api_proxy_bp)

    _register_error_handlers(app, logger)

    logger.info(
        "Client application initialized: env=%s api_base_url=%s secure_cookies=%s",
        env_name,
        app.config.get("API_BASE_URL"),
        app.config.get("SESSION_COOKIE_SECURE"),
    )
    return app


def _register_error_handlers(app: Flask, logger: logging.Logger) -> None:
    """Handle CSRF errors and unexpected exceptions gracefully."""

    @app.errorhandler(CSRFError)
    def handle_csrf_error(exc: CSRFError):
        logger.warning("CSRF validation failed on %s %s", request.method, request.path)
        if request.path.startswith("/api/") or request.is_json or request.headers.get("X-Requested-With") == "XMLHttpRequest":
            return jsonify({"error": f"Security token invalid or missing ({exc.description}). Please refresh the page."}), 400
        return (
            render_template(
                "error.html",
                code=400,
                title="Invalid Request",
                message="Your form session expired or CSRF token was missing. Please refresh and try again.",
                back_url=url_for("auth.login_page"),
            ),
            400,
        )

    @app.errorhandler(Exception)
    def handle_unexpected_error(exc: Exception):
        logger.exception("Unhandled exception in client app: %s", type(exc).__name__)
        if request.path.startswith("/api/") or request.is_json or request.headers.get("X-Requested-With") == "XMLHttpRequest":
            return jsonify({"error": "An unexpected client application error occurred."}), 500
        return (
            render_template(
                "error.html",
                code=500,
                title="Server Error",
                message="An unexpected error occurred. Please try again shortly.",
                back_url=url_for("auth.index"),
            ),
            500,
        )
