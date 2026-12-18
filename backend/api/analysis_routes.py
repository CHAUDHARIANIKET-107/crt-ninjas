"""Analysis / read API: regulations, sections, impact graph."""
import logging

from flask import Blueprint, jsonify

from services import firestore_store as store
from services import pipeline

logger = logging.getLogger(__name__)
bp = Blueprint("analysis", __name__, url_prefix="/api")


def _strip_embeddings(sections: list[dict]) -> list[dict]:
    """Drop bulky embedding vectors before sending sections to the client."""
    return [{k: v for k, v in s.items() if k != "embedding"} for s in sections]


@bp.route("/regulations", methods=["GET"])
def list_regulations():
    regs = store.list_regulations()
    for reg in regs:
        reg.pop("raw_text", None)
    return jsonify({"regulations": regs, "count": len(regs)})


@bp.route("/regulations/<reg_id>", methods=["GET"])
def get_regulation(reg_id: str):
    reg = store.get_regulation(reg_id)
    if not reg:
        return jsonify({"error": "Regulation not found"}), 404
    sections = _strip_embeddings(store.list_sections(reg_id))
    edges = store.list_edges(reg_id)
    actions = store.list_actions(reg_id=reg_id)
    return jsonify({
        "regulation": reg,
        "sections": sections,
        "impact_edges": edges,
        "actions": actions,
    })


@bp.route("/regulations/<reg_id>/analyze", methods=["POST"])
def reanalyze(reg_id: str):
    """Re-run the analysis pipeline for an existing regulation."""
    try:
        result = pipeline.analyze_regulation(reg_id)
        return jsonify(result), 200
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 404
    except Exception as exc:  # noqa: BLE001
        logger.error("Re-analysis failed: %s", exc, exc_info=True)
        return jsonify({"error": "Analysis failed", "detail": str(exc)}), 500


@bp.route("/entities", methods=["GET"])
def list_entities():
    """Return the bank process/system/product catalogue (graph nodes)."""
    entities = [
        {k: v for k, v in e.items() if k != "embedding"}
        for e in store.list_entities()
    ]
    return jsonify({"entities": entities, "count": len(entities)})
