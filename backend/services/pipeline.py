"""End-to-end analysis pipeline orchestrator.

For an ingested regulation:
  1. NLP analysis (segment + classify clauses)              -> nlp_analysis
  2. Embed obligation clauses                               -> vertex embeddings
  3. Retrieve candidate bank entities (RAG / similarity)    -> knowledge_graph
  4. Score impact per (clause, entity) with Gemini          -> impact
  5. Persist graph edges + regulation-level impact summary  -> firestore_store
  6. Generate initial compliance actions for the workflow   -> actions
"""
import logging
from typing import Any

from services import (
    actions,
    firestore_store as store,
    impact,
    knowledge_graph as kg,
    nlp_analysis,
    vertex,
)

logger = logging.getLogger(__name__)


def analyze_regulation(reg_id: str) -> dict[str, Any]:
    """Run the full pipeline for a stored regulation and persist results."""
    reg = store.get_regulation(reg_id)
    if not reg:
        raise ValueError(f"Regulation {reg_id} not found")

    store.update_regulation(reg_id, {"status": "analyzing"})
    logger.info("Analyzing regulation %s", reg_id)

    # 1. NLP analysis --------------------------------------------------------
    analysis = nlp_analysis.analyze_regulation(reg.get("raw_text", ""))
    reg_meta = {
        "title": reg.get("title") or analysis.get("title") or "Regulatory update",
        "summary": analysis.get("summary", ""),
        "issuing_body": reg.get("issuing_body") or analysis.get("issuing_body", ""),
        "jurisdiction": reg.get("jurisdiction") or analysis.get("jurisdiction", ""),
        "effective_date": analysis.get("effective_date", ""),
        "regulation_type": analysis.get("regulation_type", ""),
        "topics": analysis.get("topics", []),
    }
    store.update_regulation(reg_id, reg_meta)
    reg.update(reg_meta)
    reg["id"] = reg_id

    sections = analysis.get("sections", [])

    # 2. Embed obligation-bearing clauses ------------------------------------
    obligation_sections = [s for s in sections if s.get("is_obligation")]
    if obligation_sections:
        embeddings = vertex.embed_texts(
            [f"{s['heading']}. {s['text']}" for s in obligation_sections]
        )
        for section, emb in zip(obligation_sections, embeddings):
            section["embedding"] = emb

    store.add_sections(reg_id, sections)

    # 3-4. Retrieve candidates + score impact --------------------------------
    entities = store.list_entities()
    edges: list[dict[str, Any]] = []
    for section in obligation_sections:
        emb = section.get("embedding")
        if not emb:
            continue
        candidates = kg.find_candidate_entities(emb, entities)
        for entity in candidates:
            assessment = impact.assess_impact(section, entity)
            if not assessment["impacts"]:
                continue
            edges.append({
                "regulation_id": reg_id,
                "section_id": section["id"],
                "section_heading": section["heading"],
                "entity_id": entity["id"],
                "entity_name": entity["name"],
                "entity_type": entity["type"],
                "similarity": entity.get("similarity"),
                **assessment,
            })

    # 5. Persist edges + summary ---------------------------------------------
    store.add_edges(edges)
    summary = impact.summarize_regulation_impact(edges)
    store.update_regulation(reg_id, {"impact_summary": summary, "status": "analyzed"})

    # 6. Generate compliance actions -----------------------------------------
    all_actions: list[dict[str, Any]] = []
    entity_by_id = {e["id"]: e for e in entities}
    # One action-set per impacted entity (use its highest-impact edge).
    best_edge_per_entity: dict[str, dict[str, Any]] = {}
    for edge in edges:
        eid = edge["entity_id"]
        current = best_edge_per_entity.get(eid)
        if not current or edge["impact_score"] > current["impact_score"]:
            best_edge_per_entity[eid] = edge
    for eid, edge in best_edge_per_entity.items():
        entity = entity_by_id.get(eid, {"id": eid, "name": edge.get("entity_name")})
        all_actions.extend(actions.generate_actions(reg, edge, entity))
    store.add_actions(all_actions)

    logger.info("Regulation %s analyzed: %d edges, %d actions",
                reg_id, len(edges), len(all_actions))
    return {
        "regulation_id": reg_id,
        "impact_summary": summary,
        "edge_count": len(edges),
        "action_count": len(all_actions),
    }
