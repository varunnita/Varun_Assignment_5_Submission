"""Structured logging setup for the Flask Client Application."""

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

    client_logger = logging.getLogger("client_app")
    client_logger.setLevel(log_level)
    client_logger.handlers.clear()
    client_logger.propagate = True

    stream_handler = logging.StreamHandler()
    stream_handler.setLevel(log_level)
    stream_handler.setFormatter(formatter)
    client_logger.addHandler(stream_handler)

    if not app.config.get("TESTING", False):
        log_dir = os.path.abspath(os.path.join(app.root_path, "..", "logs"))
        os.makedirs(log_dir, exist_ok=True)
        file_handler = RotatingFileHandler(
            os.path.join(log_dir, "client.log"),
            maxBytes=1_000_000,
            backupCount=5,
            encoding="utf-8",
        )
        file_handler.setLevel(log_level)
        file_handler.setFormatter(formatter)
        client_logger.addHandler(file_handler)

    app.logger.handlers = client_logger.handlers
    app.logger.setLevel(log_level)
