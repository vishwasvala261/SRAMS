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
    app.secret_key = config.secret_key
    app.config.update(
        MAX_CONTENT_LENGTH=config.max_content_length,
        VITE_DEV_ORIGIN=config.vite_dev_origin,
        SESSION_COOKIE_NAME=config.session_cookie_name,
        SESSION_COOKIE_HTTPONLY=config.session_cookie_httponly,
        SESSION_COOKIE_SAMESITE=config.session_cookie_samesite,
        SESSION_COOKIE_SECURE=config.session_cookie_secure,
        PERMANENT_SESSION_LIFETIME=config.permanent_session_lifetime,
    )

    from .routes import (
        admin_engineer_routes,
        assignment_routes,
        auth_routes,
        citizen_auth_routes,
        citizen_routes,
        department_routes,
        engineer_auth_routes,
        engineer_routes,
        gis_routes,
        inspection_routes,
        location_routes,
        web_routes,
    )
    from .services.assignment_service import AssignmentService
    from .services.auth_service import AuthService
    from .services.authentication_service import AuthenticationService
    from .services.citizen_auth_service import CitizenAuthService
    from .services.citizen_service import CitizenService
    from .utils.rate_limit import SlidingWindowRateLimiter
    from .services.directory_service import LocationDirectoryService
    from .services.engineer_auth_service import EngineerAuthService
    from .services.engineer_service import EngineerService
    from .services.inspection_service import InspectionService
    from .services.notification_service import NotificationService
    from .services.registration_service import RegistrationService
    from .services.road_lookup_service import RoadLookupService

    database = database or Database(
        config.database_url, connect_args=config.database_connect_args
    )
    directory_service = directory_service or LocationDirectoryService()
    registration = RegistrationService(
        database,
        directory_service,
        password_hash_method=config.password_hash_method,
        clock=clock,
    )
    authentication = AuthenticationService(
        database,
        session_ttl_seconds=config.session_ttl_seconds,
        clock=clock,
    )
    auth_service = AuthService(
        database,
        secret_key=getattr(config, "auth_secret_key", config.secret_key),
        token_max_age_seconds=getattr(config, "auth_token_max_age_seconds", 86400),
        password_hash_method=config.password_hash_method,
    )
    rate_limiter = SlidingWindowRateLimiter()
    engineers = EngineerService(
        database,
        password_hash_method=config.password_hash_method,
        clock=clock,
    )
    engineer_auth = EngineerAuthService(
        database,
        session_ttl_seconds=config.session_ttl_seconds,
        clock=clock,
    )
    notifications = NotificationService(database, clock=clock)
    assignments = AssignmentService(database, notifications, clock=clock)
    road_lookup = RoadLookupService(
        api_base_url=config.road_lookup_api_url,
        database=database,
    )
    inspections = InspectionService(
        database,
        upload_dir=config.inspection_upload_dir,
        max_photo_size_bytes=config.max_photo_size_bytes,
        max_photos_per_inspection=config.max_photos_per_inspection,
        notifications=notifications,
        clock=clock,
    )
    citizen_auth = CitizenAuthService(
        database,
        session_ttl_seconds=config.session_ttl_seconds,
        password_hash_method=config.password_hash_method,
        clock=clock,
    )
    citizen_complaints = CitizenService(
        database,
        upload_dir=str(config.inspection_upload_dir).rstrip("\\/") + "_citizen",
        privacy_storage_dir=config.gis_privacy_storage_dir,
        ai_model_path=config.ai_damage_model_path,
        ai_enabled=config.ai_damage_enabled,
        ai_confidence_threshold=config.ai_damage_confidence_threshold,
        ai_iou_threshold=config.ai_damage_iou_threshold,
        max_attachment_bytes=config.max_photo_size_bytes,
        gis_gps_max_accuracy_m=config.gis_gps_max_accuracy_m,
        gis_gps_match_max_distance_m=config.gis_gps_match_max_distance_m,
        gis_duplicate_radius_m=config.gis_duplicate_radius_m,
        clock=clock,
    )

    app.extensions["srams"] = {
        "config": config,
        "database": database,
        "db": database,
        "directory": directory_service,
        "registration": registration,
        "authentication": authentication,
        "auth": auth_service,
        "auth_service": auth_service,
        "rate_limiter": rate_limiter,
        "engineers": engineers,
        "engineer_auth": engineer_auth,
        "citizen_auth": citizen_auth,
        "citizen_complaints": citizen_complaints,
        "inspections": inspections,
        "assignments": assignments,
        "notifications": notifications,
        "road_lookup": road_lookup,
    }

    @app.before_request
    def enforce_rate_limits():
        if not config.rate_limit_enabled or app.config.get("TESTING"):
            return None
        if request.method != "POST":
            return None
        client_ip = (request.remote_addr or "unknown").split(",")[0].strip()
        path = request.path
        if path in {
            "/api/departments/login",
            "/api/engineers/login",
            "/api/auth/login",
            "/api/engineer/auth/login",
            "/api/citizen/auth/login",
        }:
            allowed, retry_after = rate_limiter.check(f"auth:{client_ip}", limit=20, window_seconds=60)
        elif path in {"/api/departments/register", "/api/citizen/auth/register", "/api/v1/reports"}:
            allowed, retry_after = rate_limiter.check(f"write:{path}:{client_ip}", limit=30, window_seconds=60)
        else:
            return None
        if not allowed:
            resp = jsonify(
                {
                    "success": False,
                    "error": {
                        "code": "RATE_LIMIT_EXCEEDED",
                        "message": "Too many requests. Please wait before retrying.",
                    },
                }
            )
            resp.status_code = 429
            resp.headers["Retry-After"] = str(retry_after)
            return resp
        return None

    @app.after_request
    def apply_cors_headers(response):
        origin = request.headers.get("Origin", "")
        if origin in config.allowed_origins:
            response.headers["Access-Control-Allow-Origin"] = origin
            response.headers["Access-Control-Allow-Credentials"] = "true"
            response.headers["Access-Control-Allow-Methods"] = (
                "GET, POST, PUT, PATCH, DELETE, OPTIONS"
            )
            response.headers["Access-Control-Allow-Headers"] = (
                "Content-Type, Accept, Authorization, X-CSRF-Token"
            )
            response.headers["Vary"] = "Origin"
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("X-Frame-Options", "SAMEORIGIN")
        response.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
        return response

    @app.errorhandler(413)
    def payload_too_large(_error):
        return (
            jsonify(
                {
                    "success": False,
                    "error": {
                        "code": "INVALID_REQUEST",
                        "message": "Request payload exceeds the allowed size.",
                    },
                }
            ),
            413,
        )

    @app.errorhandler(405)
    def method_not_allowed(_error):
        if request.path.startswith("/api/"):
            resp = jsonify(
                {
                    "success": False,
                    "error": {
                        "code": "METHOD_NOT_ALLOWED",
                        "message": "This operation is not supported for the requested resource.",
                    },
                }
            )
            resp.status_code = 405
            resp.headers["Cache-Control"] = "no-store"
            return resp
        return "Method Not Allowed", 405

    app.register_blueprint(location_routes.bp)
    app.register_blueprint(department_routes.bp)
    app.register_blueprint(auth_routes.bp)
    app.register_blueprint(engineer_routes.bp)
    app.register_blueprint(engineer_auth_routes.bp)
    app.register_blueprint(citizen_auth_routes.bp)
    app.register_blueprint(citizen_routes.bp)
    app.register_blueprint(inspection_routes.bp)
    app.register_blueprint(assignment_routes.bp)
    app.register_blueprint(gis_routes.bp)
    app.register_blueprint(admin_engineer_routes.bp)
    app.register_blueprint(web_routes.bp)
    return app
