"""Impact assessment: given a regulatory clause and a candidate bank entity,
use Gemini to judge whether and how the clause impacts that entity.
"""
import logging
from typing import Any

from services import vertex

logger = logging.getLogger(__name__)

_SYSTEM = (
    "You are a regulatory impact-assessment engine for a global bank. Given a "
    "regulatory clause and a bank process/system/product, you decide whether the "
    "clause materially affects it and, if so, how severely. Be conservative and "
    "ground every judgement in the clause text."
)

_IMPACT_PROMPT = """A regulatory clause has been retrieved as potentially relevant to a bank entity.
Assess the impact.

REGULATORY CLAUSE:
Heading: {heading}
Text: {text}
Obligation: {obligation}

BANK ENTITY:
Name: {entity_name}
Type: {entity_type}
Description: {entity_desc}

Return a JSON object:
{{
  "impacts": boolean,              // does the clause materially affect this entity?
  "impact_level": string,         // one of "High", "Medium", "Low", "None"
  "change_type": string,          // one of "New requirement", "Amended requirement", "Clarification", "No change"
  "rationale": string,            // 1-2 sentences grounded in the clause
  "affected_aspects": [string]    // specific aspects of the entity affected (may be empty)
}}

If it does not materially affect the entity, set impacts=false, impact_level="None", change_type="No change".
"""

_LEVEL_SCORE = {"High": 3, "Medium": 2, "Low": 1, "None": 0}


def assess_impact(section: dict[str, Any], entity: dict[str, Any]) -> dict[str, Any]:
    """Run Gemini impact scoring for a (section, entity) pair."""
    prompt = _IMPACT_PROMPT.format(
        heading=section.get("heading", ""),
        text=section.get("text", "")[:1500],
        obligation=section.get("obligation_summary", "") or "N/A",
        entity_name=entity.get("name", ""),
        entity_type=entity.get("type", ""),
        entity_desc=entity.get("description", ""),
    )
    result = vertex.generate_json(prompt, system_instruction=_SYSTEM)
    level = str(result.get("impact_level", "None")).title()
    if level not in _LEVEL_SCORE:
        level = "None"
    return {
        "impacts": bool(result.get("impacts", False)) and level != "None",
        "impact_level": level,
        "impact_score": _LEVEL_SCORE[level],
        "change_type": str(result.get("change_type", "No change")).strip(),
        "rationale": str(result.get("rationale", "")).strip(),
        "affected_aspects": [str(a) for a in result.get("affected_aspects", []) if a],
    }


def summarize_regulation_impact(edges: list[dict[str, Any]]) -> dict[str, Any]:
    """Aggregate edge-level impacts into a regulation-level summary."""
    impacting = [e for e in edges if e.get("impacts")]
    if not impacting:
        return {
            "overall_impact_level": "None",
            "impacted_entity_count": 0,
            "high_count": 0,
            "medium_count": 0,
            "low_count": 0,
        }
    counts = {"High": 0, "Medium": 0, "Low": 0}
    for e in impacting:
        counts[e.get("impact_level", "Low")] = counts.get(e.get("impact_level", "Low"), 0) + 1
    if counts["High"]:
        overall = "High"
    elif counts["Medium"]:
        overall = "Medium"
    else:
        overall = "Low"
    impacted_entities = {e["entity_id"] for e in impacting}
    return {
        "overall_impact_level": overall,
        "impacted_entity_count": len(impacted_entities),
        "high_count": counts["High"],
        "medium_count": counts["Medium"],
        "low_count": counts["Low"],
    }
