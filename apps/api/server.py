"""Development server. The local profile consumes the same queue as the standalone worker."""

import os
import threading

from werkzeug.serving import is_running_from_reloader

from apps.api.main import create_app
from apps.worker.main import serve as run_worker


def serve(app):
    debug = os.getenv("FLASK_DEBUG", "0").lower() in {"1", "true", "yes"}
    stop = threading.Event()
    if not debug or is_running_from_reloader():
        if os.getenv("FUNDFORGE_WORKER", "embedded") == "embedded":
            threading.Thread(target=run_worker, args=(stop,), daemon=True, name="data-worker").start()
    try:
        app.run(
            debug=debug,
            host=os.getenv("FLASK_HOST", "127.0.0.1"),
            port=int(os.getenv("FLASK_PORT", "5000")),
            threaded=True,
        )
    finally:
        stop.set()


def main():
    serve(create_app())


if __name__ == "__main__":
    main()
