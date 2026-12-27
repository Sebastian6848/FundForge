"""Select the local API port shared by Flask and Vite during one-click startup."""

import os
import socket

from fundforge.core import settings  # noqa: F401  Load the same .env as the API.


def api_port():
    configured = os.getenv("FLASK_PORT")
    ports = range(5000, 5011)
    if configured is not None:
        if not configured.isdecimal() or not 1 <= int(configured) <= 65535:
            raise SystemExit("FLASK_PORT must be an integer between 1 and 65535.")
        ports = [int(configured)]

    for port in ports:
        with socket.socket() as probe:
            try:
                probe.bind(("127.0.0.1", port))
            except OSError as error:
                if configured is not None:
                    raise SystemExit(f"FLASK_PORT={port} is unavailable: {error}") from error
                continue
            return port
    raise SystemExit("No available API port in 5000-5010. Set FLASK_PORT explicitly.")


if __name__ == "__main__":
    print(api_port())
