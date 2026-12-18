"""Regulatory Change Impact Analyzer - backend API.

Flask app mirroring the openshift-api pattern (gunicorn on :8080, Workload
Identity Federation for GCP auth). Exposes ingestion, analysis and workflow
APIs backed by Vertex AI (Gemini + embeddings) and Firestore.
"""
import logging
import os

from flask import Flask, jsonify
from flask_cors import CORS

import config

logging.basicConfig(
    level=getattr(logging, config.LOG_LEVEL, logging.INFO),
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
)
logger = logging.getLogger(__name__)


def create_app() -> Flask:
    app = Flask(__name__)
    CORS(app)  # allow the Angular frontend (separate OpenShift route) to call the API

    from api.analysis_routes import bp as analysis_bp
    from api.ingest_routes import bp as ingest_bp
    from api.workflow_routes import bp as workflow_bp

    app.register_blueprint(ingest_bp)
    app.register_blueprint(analysis_bp)
    app.register_blueprint(workflow_bp)

    @app.route("/")
    def home():
        return jsonify({
            "status": "healthy",
            "service": "regulatory-change-impact-analyzer",
            "team": "crit-ninjas",
            "project": config.PROJECT_ID,
            "vertex_location": config.LOCATION,
            "gemini_model": config.GEMINI_MODEL,
            "embed_model": config.EMBED_MODEL,
        })

    @app.route("/debug")
    def debug():
        """Diagnostics for Workload Identity Federation (same idea as openshift-api)."""
        info = {
            "project": config.PROJECT_ID,
            "location": config.LOCATION,
            "env": {
                "GOOGLE_APPLICATION_CREDENTIALS": os.environ.get("GOOGLE_APPLICATION_CREDENTIALS"),
                "PROJECT_ID": os.environ.get("PROJECT_ID"),
                "VERTEX_LOCATION": os.environ.get("VERTEX_LOCATION"),
            },
            "wif_config_exists": os.path.exists("/var/run/secrets/gcp/config.json"),
        }
        try:
            from google.auth import default
            credentials, project = default()
            info["auth_test"] = {
                "success": True,
                "project_from_auth": project,
                "credential_type": type(credentials).__name__,
            }
        except Exception as exc:  # noqa: BLE001
            info["auth_test"] = {"success": False, "error": str(exc),
                                 "error_type": type(exc).__name__}
        return jsonify(info)

    return app


app = create_app()

if __name__ == "__main__":
    port = int(os.environ.get("PORT", "8080"))
    app.run(host="0.0.0.0", port=port, debug=(config.LOG_LEVEL == "DEBUG"))
