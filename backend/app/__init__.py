"""SRAMS Flask application factory."""

import logging
from typing import Optional

from flask import Flask, jsonify, request

from .config import Config
from .database import Database


def create_app(
    config: Optional[Config] = None,
    database: Optional[Database] = None,
    directory_service=None,
    clock=None,
) -> Flask:
    """
    `database` / `directory_service` / `clock` can be injected (used by the tests); production
    wiring builds them from environment configuration.
    """
    logging.basicConfig(
        level=logging.INFO, format="%(asctime)s [%(levelname)s] %(name)s: %(message)s"
    )
    config = config or Config.from_env()

    app = Flask(__name__, static_folder=None)
    app.config["MAX_CONTENT_LENGTH"] = config.max_content_length
    app.config["VITE_DEV_ORIGIN"] = config.vite_dev_origin

    # Imported here so `app.config` etc. are importable without pulling the whole stack.
    from .routes import department_routes, location_routes, web_routes
    from .services.directory_service import LocationDirectoryService
    from .services.registration_service import RegistrationService

    database = database or Database(config.database_url)
    directory_service = directory_service or LocationDirectoryService()
    registration = RegistrationService(
        database, directory_service, password_hash_method=config.password_hash_method, clock=clock
    )
    app.extensions["srams"] = {
        "config": config,
        "database": database,
        "directory": directory_service,
        "registration": registration,
    }

    @app.after_request
    def apply_cors_headers(response):
        origin = request.headers.get("Origin", "")
        if origin in config.allowed_origins:
            response.headers["Access-Control-Allow-Origin"] = origin
            response.headers["Access-Control-Allow-Methods"] = "GET, POST, OPTIONS"
            response.headers["Access-Control-Allow-Headers"] = "Content-Type, Accept"
            response.headers["Vary"] = "Origin"
        return response

    @app.errorhandler(413)
    def payload_too_large(_error):
        return jsonify({"success": False, "error": {"code": "INVALID_REQUEST", "message": "Invalid registration request."}}), 413

    app.register_blueprint(location_routes.bp)
    app.register_blueprint(department_routes.bp)
    app.register_blueprint(web_routes.bp)
    return app
