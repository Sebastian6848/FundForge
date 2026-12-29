from flask import Flask, jsonify
from flask_cors import CORS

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
    CORS(app, resources={r"^(?!/api/ledgers).*": {"origins": "*"}})
    app.teardown_appcontext(teardown_db)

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
