from pathlib import Path

from flask import Blueprint, current_app, jsonify

bp = Blueprint("system", __name__)


@bp.get("/")
def index():
    if (Path(current_app.static_folder) / "index.html").is_file():
        return current_app.send_static_file("index.html")
    return jsonify({"message": "Fund Analysis API is running!"})
