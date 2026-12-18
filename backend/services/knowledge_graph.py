"""Knowledge-graph mapping: link regulatory clauses (sections) to bank entities
(processes / systems / products) using embedding similarity (RAG retrieval).
"""
import logging
from typing import Any

import numpy as np

import config

logger = logging.getLogger(__name__)


def cosine_similarity(a: list[float], b: list[float]) -> float:
    va, vb = np.asarray(a, dtype=float), np.asarray(b, dtype=float)
    denom = np.linalg.norm(va) * np.linalg.norm(vb)
    if denom == 0:
        return 0.0
    return float(np.dot(va, vb) / denom)


def find_candidate_entities(
    section_embedding: list[float],
    entities: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    """Return the top-N bank entities most similar to a section, above threshold.

    Each returned item is the entity dict augmented with a `similarity` score.
    """
    scored: list[dict[str, Any]] = []
    for entity in entities:
        emb = entity.get("embedding")
        if not emb:
            continue
        score = cosine_similarity(section_embedding, emb)
        if score >= config.SIMILARITY_THRESHOLD:
            scored.append({**entity, "similarity": round(score, 4)})
    scored.sort(key=lambda e: e["similarity"], reverse=True)
    return scored[: config.MAX_CANDIDATES_PER_SECTION]
