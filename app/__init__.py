"""Inter-Department Follow-Up Tracker (CEN 4010 Final Project prototype)."""
import os
import secrets

from flask import Flask, g

from . import db
from .notify import StubNotifier


def create_app(config=None):
    app = Flask(__name__)
    app.config.update(
        DATABASE=os.environ.get("TRACKER_DB", "tracker.db"),
        SECRET_KEY=os.environ.get("SECRET_KEY") or secrets.token_hex(32),
        SESSION_COOKIE_HTTPONLY=True,
        SESSION_COOKIE_SAMESITE="Lax",
    )
    if config:
        app.config.update(config)
    app.notifier = StubNotifier(available=True)

    def get_conn():
        if "conn" not in g:
            g.conn = db.connect(app.config["DATABASE"])
        return g.conn

    app.get_conn = get_conn

    @app.teardown_appcontext
    def close_conn(_exc):
        conn = g.pop("conn", None)
        if conn is not None:
            conn.close()

    with app.app_context():
        db.init_db(get_conn())

    from .routes import bp
    app.register_blueprint(bp)
    return app
