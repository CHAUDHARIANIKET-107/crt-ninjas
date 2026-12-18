"""Compliance workflow API: list and update suggested action items."""
import logging

from flask import Blueprint, jsonify, request

from services import firestore_store as store

logger = logging.getLogger(__name__)
bp = Blueprint("workflow", __name__, url_prefix="/api")

_VALID_STATUS = {"new", "in_review", "approved", "dismissed", "done"}
_UPDATABLE = {"status", "assignee", "notes", "priority"}


@bp.route("/actions", methods=["GET"])
def list_actions():
    reg_id = request.args.get("regulation_id")
    status = request.args.get("status")
    actions = store.list_actions(reg_id=reg_id, status=status)
    return jsonify({"actions": actions, "count": len(actions)})


@bp.route("/actions/<action_id>", methods=["PATCH"])
def update_action(action_id: str):
    body = request.get_json(silent=True) or {}
    fields = {k: v for k, v in body.items() if k in _UPDATABLE}
    if not fields:
        return jsonify({"error": "No updatable fields provided"}), 400
    if "status" in fields and fields["status"] not in _VALID_STATUS:
        return jsonify({"error": f"Invalid status. Allowed: {sorted(_VALID_STATUS)}"}), 400
    updated = store.update_action(action_id, fields)
    if not updated:
        return jsonify({"error": "Action not found"}), 404
    return jsonify(updated)
