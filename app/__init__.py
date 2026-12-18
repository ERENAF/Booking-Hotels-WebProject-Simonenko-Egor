import sys

import os
import sqlite3

import time
from datetime import timedelta
from flask import Flask, request,send_from_directory,render_template,request,g
from flask_sqlalchemy import SQLAlchemy
from flask_migrate import Migrate
from dotenv import load_dotenv
from flask_swagger_ui import get_swaggerui_blueprint
from sqlalchemy import event
from sqlalchemy.engine import Engine

load_dotenv()

db = SQLAlchemy()
migrate = Migrate()

@event.listens_for(Engine, "connect")
def _set_sqlite_pragma(
    dbapi_connection,
    connection_record
):
    if isinstance(
        dbapi_connection,
        sqlite3.Connection
    ):
        cursor = dbapi_connection.cursor()
        if os.getenv("DB_MIGRATION") == "1":
            cursor.execute("PRAGMA foreign_keys=OFF")
        else:
            cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()

def create_app():
    app = Flask(__name__)

    db_url = os.getenv("DATABASE_URL","sqlite:///booking.db")
    app.config["SQLALCHEMY_DATABASE_URI"] = db_url
    app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False

    app.config["JWT_SECRET"] = os.environ["JWT_SECRET"]

    #Cookie и сессии

    app.config["SECRET_KEY"] = os.environ["SESSION_SECRET"]

    app.config["SESSION_COOKIE_NAME"] = "hotel_session"
    app.config["SESSION_COOKIE_HTTPONLY"] = True
    app.config["SESSION_COOKIE_SAMESITE"] = "Lax"
    app.config["SESSION_COOKIE_SECURE"] = False

    app.config["PERMANENT_SESSION_LIFETIME"] = timedelta(hours=1)
    app.config["SESSION_REFRESH_EACH_REQUEST"] = False

    app.config["JWT_TTL"] = int(
        os.getenv("JWT_TTL", "3600")
    )


    app.config["ADMIN_USERNAME"] = os.getenv(
        "ADMIN_USERNAME",
        "admin"
    )

    app.config["ADMIN_PASSWORD"] = os.environ[
        "ADMIN_PASSWORD"
    ]

    if not app.config["JWT_SECRET"]:
        raise RuntimeError("JWT_SECRET is empty")

    if app.config["JWT_TTL"] <= 0:
        raise RuntimeError("JWT_TTL must be positive")

    db.init_app(app)

    migrate.init_app(app,db,render_as_batch=True)

    from . import models

    SWAGGER_URL = '/docs'
    API_URL = '/static/openapi.json'

    swaggerui_blueprint = get_swaggerui_blueprint(
        SWAGGER_URL,
        API_URL,
        config={'app_name': "Booking Hotels API"}
    )
    app.register_blueprint(swaggerui_blueprint, url_prefix=SWAGGER_URL)

    @app.route("/static/openapi.json")
    def serve_openapi():
        root = os.path.dirname(os.path.abspath(__file__))   # папка app/
        project_root = os.path.dirname(root)                 # папка backend-template/
        return send_from_directory(project_root, "openapi.json")

    from .routes import bp
    from .auth import auth_bp,seed_admin
    app.register_blueprint(bp)
    app.register_blueprint(auth_bp)

    @app.cli.command("seed-admin")
    def seed_admin_command():

        seed_admin()

        print("Admin initialized successfully")

    # --- Главная страница ---

    @app.get("/")
    def index():
        return render_template("index.html")


    # --- Заголовки безопасности ---

    @app.after_request
    def security_headers(response):

        response.headers["X-Content-Type-Options"] = "nosniff"

        if request.endpoint == "index":

            response.headers["Content-Security-Policy"] = (
                "default-src 'self'; "
                "script-src 'self'; "
                "style-src 'self'; "
                "img-src 'self' data:; "
                "connect-src 'self'; "
                "object-src 'none'; "
                "frame-ancestors 'none'; "
                "base-uri 'none'; "
                "form-action 'self'"
            )

        if request.path.startswith("/auth/"):
            response.headers["Cache-Control"] = "no-store"

        return response

    @app.before_request
    def start_timer():
        g.start_time = time.perf_counter()

    @app.after_request
    def log_request(response):
        start = g.get("start_time")

        if start is not None:
            duration = (time.perf_counter() - start) * 1000
            timing = f"{duration:.2f} ms"
        else:
            timing = "unknown"

        print(
            f"{request.method} {request.path} "
            f"status={response.status_code} "
            f"duration={timing}",
            file=sys.stdout,
            flush=True
        )

        return response

    return app
