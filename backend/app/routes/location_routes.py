"""Government directory lookup endpoints (unchanged behaviour from Level 2)."""

from flask import Blueprint, current_app, jsonify, request

bp = Blueprint("locations", __name__, url_prefix="/api/locations")


def _directory():
    return current_app.extensions["srams"]["directory"]


@bp.get("/health")
def health():
    return jsonify({"status": "ok"}), 200


@bp.get("/states")
def list_states():
    try:
        return jsonify(_directory().get_states()), 200
    except Exception:
        current_app.logger.exception("State lookup failed")
        return jsonify({"error": "Unable to load states at this time. Please try again."}), 502


@bp.get("/districts")
def list_districts():
    state_id = request.args.get("state_id", "").strip()
    if not state_id:
        return jsonify({"error": "State selection is required."}), 400
    try:
        return jsonify(_directory().get_districts(state_id)), 200
    except Exception:
        current_app.logger.exception("District lookup failed")
        return jsonify({"error": "Unable to load districts at this time. Please try again."}), 502


@bp.get("/subdistricts")
def list_subdistricts():
    district_id = request.args.get("district_id", "").strip()
    state_id = request.args.get("state_id", "").strip()
    if not district_id and not state_id:
        return jsonify({"error": "Specify district_id, state_id, or both."}), 400
    try:
        return jsonify(
            _directory().get_subdistricts(
                district_id=district_id or None,
                state_id=state_id or None,
            )
        ), 200
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 400
    except Exception:
        current_app.logger.exception("Subdistrict lookup failed")
        return jsonify({"error": "Unable to load subdistricts at this time. Please try again."}), 502


@bp.get("/body-types")
def list_body_types():
    return jsonify(_directory().get_body_types()), 200


@bp.get("/bodies")
def list_governing_bodies():
    district_id = request.args.get("district_id", "").strip()
    body_type = request.args.get("type", "").strip()
    state_id = request.args.get("state_id", "").strip() or None

    if not district_id or not body_type:
        return jsonify({"error": "District and governing body type are required."}), 400

    try:
        return (
            jsonify(
                _directory().get_governing_bodies(
                    district_id=district_id, body_type=body_type, state_id=state_id
                )
            ),
            200,
        )
    except ValueError:
        return jsonify({"error": "Invalid governing body category selected."}), 400
    except Exception:
        current_app.logger.exception("Governing body lookup failed")
        return (
            jsonify({"error": "Unable to load governing bodies at this time. Please try again."}),
            502,
        )
