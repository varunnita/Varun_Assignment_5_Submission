"""Entry point for running the Employee Leave Management Flask Client."""

import os
from dotenv import load_dotenv

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
load_dotenv(os.path.join(BASE_DIR, ".env"))

from app import create_app  # noqa: E402

app = create_app()

if __name__ == "__main__":
    port = int(os.environ.get("CLIENT_PORT", "5000"))
    debug = os.environ.get("FLASK_ENV", "development").lower() == "development"
    app.run(host="127.0.0.1", port=port, debug=debug)
