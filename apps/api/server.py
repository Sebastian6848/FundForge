"""Development server for the local API."""

import os

from apps.api.main import create_app


def serve(app):
    app.run(
        debug=os.getenv("FLASK_DEBUG", "0").lower() in {"1", "true", "yes"},
        host=os.getenv("FLASK_HOST", "127.0.0.1"),
        port=int(os.getenv("FLASK_PORT", "5176")),
        threaded=True,
    )


def main():
    serve(create_app())


if __name__ == "__main__":
    main()
