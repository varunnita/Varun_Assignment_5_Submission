"""Structured logging setup for the REST API application."""

import logging
import os
from logging.handlers import RotatingFileHandler


def configure_logging(app) -> None:
    """Configure rotating file and console logging without exposing secrets."""
    log_level_name = str(app.config.get("LOG_LEVEL", "INFO")).upper()
    log_level = getattr(logging, log_level_name, logging.INFO)

    formatter = logging.Formatter(
        "[%(asctime)s] %(levelname)s [%(name)s] [%(module)s:%(lineno)d] %(message)s"
    )

    api_logger = logging.getLogger("api_app")
    api_logger.setLevel(log_level)
    api_logger.handlers.clear()
    api_logger.propagate = True

    stream_handler = logging.StreamHandler()
    stream_handler.setLevel(log_level)
    stream_handler.setFormatter(formatter)
    api_logger.addHandler(stream_handler)

    if not app.config.get("TESTING", False):
        log_dir = os.path.abspath(os.path.join(app.root_path, "..", "logs"))
        os.makedirs(log_dir, exist_ok=True)
        file_handler = RotatingFileHandler(
            os.path.join(log_dir, "api.log"),
            maxBytes=1_000_000,
            backupCount=5,
            encoding="utf-8",
        )
        file_handler.setLevel(log_level)
        file_handler.setFormatter(formatter)
        api_logger.addHandler(file_handler)

    app.logger.handlers = api_logger.handlers
    app.logger.setLevel(log_level)
