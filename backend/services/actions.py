"""Generate initial compliance actions / reviews for impacted bank entities."""
import logging
from typing import Any

from services import vertex

logger = logging.getLogger(__name__)

_SYSTEM = (
    "You are a compliance operations lead at a global bank. You translate "
    "regulatory impacts into concrete, actionable first-response tasks for the "
    "relevant teams. Actions must be specific, realistic and proportionate to "
    "the impact."
)

_ACTIONS_PROMPT = """A regulatory change impacts a bank entity. Propose initial compliance actions.

REGULATION: {reg_title}
SUMMARY: {reg_summary}

IMPACTED ENTITY:
Name: {entity_name} ({entity_type})
Description: {entity_desc}
Impact level: {impact_level}
Change type: {change_type}
Rationale: {rationale}

Return a JSON array (1-3 items) of actions:
[
  {{
    "title": string,          // short imperative action title
    "description": string,    // what to do and why (1-2 sentences)
    "priority": string,       // "High", "Medium" or "Low"
    "owner_role": string,     // suggested owning team/role, e.g. "AML Compliance", "IT Change"
    "action_type": string     // "Policy review", "System change", "Control update", "Assessment", "Training"
  }}
]
"""

_PRIORITY = {"High", "Medium", "Low"}


def generate_actions(regulation: dict[str, Any], edge: dict[str, Any],
                     entity: dict[str, Any]) -> list[dict[str, Any]]:
    """Produce suggested compliance actions for one impacted (edge) entity."""
    prompt = _ACTIONS_PROMPT.format(
        reg_title=regulation.get("title", "Regulatory update"),
        reg_summary=regulation.get("summary", ""),
        entity_name=entity.get("name", ""),
        entity_type=entity.get("type", ""),
        entity_desc=entity.get("description", ""),
        impact_level=edge.get("impact_level", ""),
        change_type=edge.get("change_type", ""),
        rationale=edge.get("rationale", ""),
    )
    items = vertex.generate_json(prompt, system_instruction=_SYSTEM)
    if not isinstance(items, list):
        items = []

    actions: list[dict[str, Any]] = []
    for item in items:
        if not isinstance(item, dict):
            continue
        priority = str(item.get("priority", "Medium")).title()
        if priority not in _PRIORITY:
            priority = "Medium"
        actions.append({
            "regulation_id": regulation.get("id"),
            "entity_id": entity.get("id"),
            "entity_name": entity.get("name"),
            "title": str(item.get("title", "")).strip(),
            "description": str(item.get("description", "")).strip(),
            "priority": priority,
            "owner_role": str(item.get("owner_role", "")).strip(),
            "action_type": str(item.get("action_type", "")).strip(),
            "status": "new",
            "assignee": "",
            "notes": "",
        })
    return actions
