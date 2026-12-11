"""
Browser session cookie management, CSRF verification, and route-protection decorator.

* Prevents session fixation by clearing all pre-existing session keys before binding
  a newly minted server-side session token.
* Enforces `X-CSRF-Token` + Origin checks on state-changing authenticated requests.
"""

import functools
import secrets
from typing import Optional, Set

from flask import current_app, g, jsonify, request, session

SESSION_COOKIE_KEY = "sid"
ENGINEER_SESSION_COOKIE_KEY = "esid"
CITIZEN_SESSION_COOKIE_KEY = "csid"
CSRF_HEADER_NAME = "X-CSRF-Token"
MUTATING_METHODS = {"POST", "PUT", "PATCH", "DELETE"}


def read_browser_session_token() -> Optional[str]:
    token = session.get(SESSION_COOKIE_KEY)
    return token if isinstance(token, str) and token else None


def establish_browser_session(raw_token: str) -> None:
    """Replace any pre-login session payload to prevent session fixation."""
    session.clear()
    session[SESSION_COOKIE_KEY] = raw_token
    session.permanent = True
    session.modified = True


def clear_browser_session() -> None:
    session.clear()
    session.modified = True


def read_engineer_session_token() -> Optional[str]:
    token = session.get(ENGINEER_SESSION_COOKIE_KEY)
    return token if isinstance(token, str) and token else None


def establish_engineer_session(raw_token: str) -> None:
    """Store engineer session token in its dedicated key without disturbing admin sessions."""
    session[ENGINEER_SESSION_COOKIE_KEY] = raw_token
    session.permanent = True
    session.modified = True


def clear_engineer_session() -> None:
    """Remove only the engineer session key so concurrent admin sessions remain intact."""
    if ENGINEER_SESSION_COOKIE_KEY in session:
        session.pop(ENGINEER_SESSION_COOKIE_KEY, None)
        session.modified = True


def is_valid_csrf_request(expected_csrf_token: str, allowed_origins: Set[str]) -> bool:
    """
    Validate CSRF protection for cookie-authenticated state-changing requests:
    1. If an Origin header is sent by the browser, it must belong to `allowed_origins`.
    2. `X-CSRF-Token` header must match the session's server-side CSRF token.
    """
    origin = request.headers.get("Origin", "").strip()
    if origin and origin not in allowed_origins:
        return False

    supplied_token = request.headers.get(CSRF_HEADER_NAME, "").strip()
    if not supplied_token or not expected_csrf_token:
        return False

    return secrets.compare_digest(supplied_token, expected_csrf_token)


def _unauthorized_json(message: str = "Authentication required.", code: str = "UNAUTHORIZED", status: int = 401):
    resp = jsonify(
        {
            "success": False,
            "authenticated": False,
            "error": {"code": code, "message": message},
        }
    )
    resp.status_code = status
    resp.headers["Cache-Control"] = "no-store"
    return resp


def require_admin_auth(view_func):
    """
    Decorator protecting backend administration endpoints.
    Verifies the active server-side session against MySQL and enforces CSRF on writes.
    """

    @functools.wraps(view_func)
    def wrapped(*args, **kwargs):
        from ..services.authentication_service import AuthError

        raw_token = read_browser_session_token()
        if not raw_token:
            clear_browser_session()
            return _unauthorized_json()

        srams_ext = current_app.extensions["srams"]
        auth_service = srams_ext["authentication"]
        config = srams_ext["config"]

        try:
            auth_ctx = auth_service.verify_session(raw_token)
        except AuthError as exc:
            clear_browser_session()
            return _unauthorized_json(exc.message, exc.code, exc.status)

        if request.method in MUTATING_METHODS:
            if not is_valid_csrf_request(auth_ctx["csrf_token"], config.allowed_origins):
                return _unauthorized_json(
                    "Invalid or missing security token. Please refresh and try again.",
                    code="CSRF_INVALID",
                    status=403,
                )

        g.admin_auth = auth_ctx
        return view_func(*args, **kwargs)

    return wrapped


def require_engineer_auth(view_func):
    """
    Decorator protecting backend Civil Engineer endpoints.
    Verifies the active server-side engineer session against MySQL and enforces CSRF on writes.
    """

    @functools.wraps(view_func)
    def wrapped(*args, **kwargs):
        from ..services.engineer_auth_service import EngineerAuthError

        raw_token = read_engineer_session_token()
        if not raw_token:
            clear_engineer_session()
            return _unauthorized_json()

        srams_ext = current_app.extensions["srams"]
        eng_auth_service = srams_ext["engineer_auth"]
        config = srams_ext["config"]

        try:
            auth_ctx = eng_auth_service.verify_session(raw_token)
        except EngineerAuthError as exc:
            clear_engineer_session()
            return _unauthorized_json(exc.message, exc.code, exc.status)

        if request.method in MUTATING_METHODS:
            if not is_valid_csrf_request(auth_ctx["csrf_token"], config.allowed_origins):
                return _unauthorized_json(
                    "Invalid or missing security token. Please refresh and try again.",
                    code="CSRF_INVALID",
                    status=403,
                )

        g.engineer_auth = auth_ctx
        return view_func(*args, **kwargs)

    return wrapped


def read_citizen_session_token() -> Optional[str]:
    token = session.get(CITIZEN_SESSION_COOKIE_KEY)
    return token if isinstance(token, str) and token else None


def establish_citizen_session(raw_token: str) -> None:
    """Store citizen session token in its dedicated key without disturbing staff sessions."""
    session[CITIZEN_SESSION_COOKIE_KEY] = raw_token
    session.permanent = True
    session.modified = True


def clear_citizen_session() -> None:
    """Remove only the citizen session key so concurrent staff sessions remain intact."""
    if CITIZEN_SESSION_COOKIE_KEY in session:
        session.pop(CITIZEN_SESSION_COOKIE_KEY, None)
        session.modified = True


def require_citizen_auth(view_func):
    """
    Decorator protecting backend Citizen endpoints.
    Verifies the active server-side citizen session against MySQL and enforces CSRF on writes.
    """

    @functools.wraps(view_func)
    def wrapped(*args, **kwargs):
        from ..services.citizen_auth_service import CitizenAuthError

        raw_token = read_citizen_session_token()
        if not raw_token:
            clear_citizen_session()
            return _unauthorized_json()

        srams_ext = current_app.extensions["srams"]
        citizen_auth_service = srams_ext["citizen_auth"]
        config = srams_ext["config"]

        try:
            auth_ctx = citizen_auth_service.verify_session(raw_token)
        except CitizenAuthError as exc:
            clear_citizen_session()
            return _unauthorized_json(exc.message, exc.code, exc.status)

        if request.method in MUTATING_METHODS:
            if not is_valid_csrf_request(auth_ctx["csrf_token"], config.allowed_origins):
                return _unauthorized_json(
                    "Invalid or missing security token. Please refresh and try again.",
                    code="CSRF_INVALID",
                    status=403,
                )

        g.citizen_auth = auth_ctx
        return view_func(*args, **kwargs)

    return wrapped
