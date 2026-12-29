from flask import g, request
from werkzeug.exceptions import BadRequest

from fundforge.infrastructure.database.session import SessionLocal


def get_db():
    if 'db' not in g:
        g.db = SessionLocal()
    return g.db


def teardown_db(exception):
    db = g.pop('db', None)
    if db is not None:
        db.close()


def json_object():
    body = request.get_json()
    if not isinstance(body, dict):
        raise BadRequest("请提供 JSON 对象")
    return body
