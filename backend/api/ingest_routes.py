"""Ingestion API: manual upload / text ingest and scheduled feed pulls."""
import logging

from flask import Blueprint, jsonify, request

from services import ingestion

logger = logging.getLogger(__name__)
bp = Blueprint("ingest", __name__, url_prefix="/api")


@bp.route("/regulations", methods=["POST"])
def create_regulation():
    """Ingest a regulation via file upload (multipart) or JSON text body."""
    try:
        if request.files:
            file = next(iter(request.files.values()))
            data = file.read()
            form = request.form
            result = ingestion.ingest_upload(
                data=data,
                filename=file.filename or "upload",
                content_type=file.mimetype or "",
                title=form.get("title", file.filename or ""),
                jurisdiction=form.get("jurisdiction", ""),
                issuing_body=form.get("issuing_body", ""),
                url=form.get("url", ""),
            )
        else:
            body = request.get_json(silent=True) or {}
            text = body.get("text", "")
            if not text:
                return jsonify({"error": "Provide a file upload or JSON 'text'"}), 400
            result = ingestion.ingest_document(
                raw_text=text,
                title=body.get("title", ""),
                source=body.get("source", "manual-upload"),
                jurisdiction=body.get("jurisdiction", ""),
                issuing_body=body.get("issuing_body", ""),
                url=body.get("url", ""),
            )
        return jsonify(result), 201
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 400
    except Exception as exc:  # noqa: BLE001
        logger.error("Ingestion failed: %s", exc, exc_info=True)
        return jsonify({"error": "Ingestion failed", "detail": str(exc)}), 500


@bp.route("/ingest/pull", methods=["POST"])
def pull():
    """Trigger a pull from configured regulatory feeds (EUR-Lex, FCA)."""
    try:
        body = request.get_json(silent=True) or {}
        max_per_feed = int(body.get("max_per_feed", 3))
        result = ingestion.pull_sources(max_per_feed=max_per_feed)
        return jsonify(result), 200
    except Exception as exc:  # noqa: BLE001
        logger.error("Pull failed: %s", exc, exc_info=True)
        return jsonify({"error": "Pull failed", "detail": str(exc)}), 500
