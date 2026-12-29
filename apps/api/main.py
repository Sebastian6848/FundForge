from flask import Flask, jsonify, request
from werkzeug.exceptions import HTTPException

from fundforge.core.errors import ServiceError
from fundforge.core.settings import STATIC_DIR
from fundforge.infrastructure.database.session import init_db

from .dependencies import teardown_db
from .routes import system
from .routes.analysis import backtesting
from .routes.instruments import funds, market, overview
from .routes.workspace import ledgers, research, watchlist


def create_app(*, initialize_database=True):
    static = STATIC_DIR
    app = Flask(__name__, static_folder=str(static), static_url_path="")
    app.teardown_appcontext(teardown_db)

    @app.before_request
    def check_write_origin():
        if request.method in {"POST", "PUT", "PATCH", "DELETE"}:
            origin = request.headers.get("Origin")
            if origin and origin != request.host_url.rstrip("/"):
                return jsonify(error="仅允许同源写入"), 403

    @app.errorhandler(HTTPException)
    def http_error(error):
        response = error.get_response()
        if request.path.startswith("/api/"):
            response.data = app.json.dumps({"error": error.description})
            response.content_type = "application/json"
        return response

    @app.errorhandler(ServiceError)
    def service_error(error):
        return jsonify(error.payload), error.status

    for blueprint in (
        overview.bp,
        system.bp,
        funds.bp,
        market.bp,
        watchlist.bp,
        backtesting.bp,
        research.bp,
        ledgers.bp,
    ):
        app.register_blueprint(blueprint)

    if initialize_database:
        init_db()
    return app
