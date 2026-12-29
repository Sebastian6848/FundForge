"""Fail before starting dependent services if the single workspace port is occupied."""

import socket


def api_port():
    port = 5176
    with socket.socket() as probe:
        if hasattr(socket, "SO_EXCLUSIVEADDRUSE"):
            probe.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
        else:
            probe.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        try:
            probe.bind(("127.0.0.1", port))
        except OSError as error:
            raise SystemExit(f"FundForge http://localhost:{port} is unavailable: {error}") from error
    return port


if __name__ == "__main__":
    print(api_port())
